"""FM27 Kadro ve Taktik Analizi: Streamlit arayüzü."""
from __future__ import annotations

import base64
import hashlib
import io
import re
from pathlib import Path

import pandas as pd
import streamlit as st

from src.analyzer import MAX_STARS, find_stars, rate_players, team_profile, zone_depth
from src.exports import latest_export
from src.instructions_config import CARDS, IN_POSSESSION, OUT_OF_POSSESSION, Card
from src.parser import MissingAttributesError, ParsedSquad, SquadParseError, parse_squad
from src.roles_config import BY_KEY, IP, IP_FORMATIONS, OOP, OOP_FORMATIONS, POSITION_LABELS, ROLES
from src.tactic_engine import Instruction, Tactic, choose_tactics, clash
from src.visualizer import ASPECT, BACKGROUND, draw_tactic, phase_svg

SAMPLE = Path(__file__).parent / "data" / "sample_squad.html"
STYLE = Path(__file__).parent / "src" / "style.css"
EXPORT_STEPS = """
1. FM27'de **Kadro** ekranını aç.
2. Görünüm menüsünden **Create Copy Of Current View** (geçerli görünümün kopyasını oluştur) seçeneğini seç.
3. Bu görünüme elle **bir tane** özellik sütunu ekle, örneğin Bitiricilik.
4. **Ctrl+F8**'e bas. Eklenti 47 özellik sütununun tamamını ekler.
5. Hiçbir oyuncuyu seçmeden **F8**'e bas.
6. Soldaki **Oyundan Son Kadroyu Al** butonuna bas ya da `Belgeler/Sports Interactive/Football Manager 27/exports`
   klasöründeki yeni `.html` dosyasını yükle.

1-4. adımlar bir kereliktir. Sonraki seferlerde aynı görünüm açıkken yalnızca **F8**'e basman yeter.
"""
EXPORT_SHORT = """
**Eklenti kuruluysa:**
- Oyunda **Kadro** ekranını aç.
- İlk seferde görünümü kopyala, bir özellik sütunu ekle, **Ctrl+F8**'e bas.
- Oyuncu seçmeden **F8**'e bas.
- **Oyundan Son Kadroyu Al**'a bas ya da dosyayı yükle.
"""
AFTER_TRANSFER = "**Transferden sonra** kadroyu **F8** ile yeniden dışa aktar ve buradan tekrar aç."
Wanted = tuple[str, str] | None  # (topa sahipken, top rakipteyken) diziliş anahtarları; tercih yoksa None
Forced = tuple[tuple[str, str], ...]  # kesin oynayacaklar: (oyuncu, topa sahipkenki mevki)
STARS_NOTE = (
    "Yıldızları yalnızca statü değil, uygulamanın hesabı belirler: yetenek, maaş, piyasa değeri ve statü birlikte sayılır. "
    "Yıldız olmak seçimde avantaj sağlar ama ilk 11'i garanti etmez; plandaki yere uyumu çok düşükse oyuncu yine yedek kalır."
)
SCORE = st.column_config.NumberColumn("Uyum", format="%%%.0f", width="small")


def plain(text: str) -> str:
    """Dosyadan gelen metni Markdown'da düz yazı yapar; içindeki bağlantı ve resimler çalışmaz."""
    return re.sub(r"([\\`*_{}\[\]()<>#+!|$~:&-])", r"\\\1", text)


st.set_page_config(page_title="FM27 Kadro ve Taktik Analizi", page_icon="⚽", layout="wide")


@st.cache_data(show_spinner="Kadro inceleniyor...", max_entries=8)
def analyse(raw: bytes, excluded: tuple[str, ...], stars: tuple[str, ...], wanted: Wanted, forced: Forced):
    parsed = parse_squad(raw)
    squad = parsed.df[~parsed.df["name"].isin(excluded)].reset_index(drop=True)
    profile = team_profile(squad)
    return parsed, squad, rate_players(squad), profile, choose_tactics(squad, profile, stars, wanted, forced)


@st.cache_data(show_spinner=False, max_entries=16)
def tactic_maps(_tactic: Tactic, title: str, raw: bytes, excluded: tuple[str, ...], stars: tuple[str, ...],
                wanted: Wanted, forced: Forced) -> tuple[bytes, bytes, bytes]:
    """(topa sahipken SVG, top rakipteyken SVG, indirilecek PNG)"""
    png = io.BytesIO()
    draw_tactic(_tactic, title).savefig(png, format="png", dpi=200, facecolor=BACKGROUND)
    return phase_svg(_tactic, IP), phase_svg(_tactic, OOP), png.getvalue()


def show_maps(maps: dict[str, bytes]) -> None:
    """Haritaları pencereye sığdırır: yan yana durur, yüksekliği taşmaz, dar pencerede alt alta geçer."""
    images = "".join(
        f'<img alt="{label} saha haritası" src="data:image/svg+xml;base64,{base64.b64encode(svg).decode()}" '
        f'style="width:min(560px, calc(50% - 6px), calc((100vh - 120px) * {ASPECT:.3f}));min-width:min(100%, 340px);height:auto">'
        for label, svg in maps.items()
    )
    st.html(f'<div style="display:flex;flex-wrap:wrap;justify-content:center;gap:12px">{images}</div>')


def sidebar() -> bytes | None:
    with st.sidebar:
        st.header("Kadro dosyası")
        upload = st.file_uploader("FM HTML kadro dosyası", type=["html", "htm", "rtf"], key="upload")
        upload_id = upload.file_id if upload else ""
        # Butonla açılan kadro, yeni bir dosya yüklenene kadar geçerlidir.
        if export := latest_export():
            if st.button("Oyundan Son Kadroyu Al", type="primary", width="stretch"):
                st.session_state["picked"] = (upload_id, export.name, export.read_bytes())
            st.caption(f"En yeni dosya: {plain(export.name)}")
        if st.button("Örnek Kadroyla Test Et", width="stretch"):
            st.session_state["picked"] = (upload_id, "Örnek kadro", SAMPLE.read_bytes())
        st.caption(
            "FM27'de yerleşik HTML dışa aktarma yok. FM24 düzeninde HTML veren topluluk "
            "eklentisinin kurulumu README'de."
        )
        raw = upload.getvalue() if upload else None
        picked = st.session_state.get("picked")
        if picked and picked[0] == upload_id:
            st.success(f"Açık olan: {plain(picked[1])}")
            raw = picked[2]
        st.markdown(EXPORT_SHORT)
        st.info(AFTER_TRANSFER)
    return raw


def show_summary(squad: pd.DataFrame, rated: pd.DataFrame, profile) -> None:
    st.subheader("Kadro Özeti")
    cols = st.container(key="summary").columns(4)
    cols[0].metric("Toplam oyuncu", len(squad))
    known_ages = squad.loc[squad["age"] > 0, "age"]
    cols[1].metric("Yaş ortalaması", f"{known_ages.mean():.1f}" if len(known_ages) else "-")
    cols[2].metric("En iyi 11 ortalaması", f"%{rated['best_score'].head(11).mean():.0f}")
    cols[3].metric("En iyi oyuncu", plain(rated.at[0, "name"]))

    left, right = st.columns(2)
    for column, key, title, items in (
        (left, "strengths", "En Güçlü 3 Özellik", profile.strengths),
        (right, "weaknesses", "Zayıf Kalan Özellikler", profile.weaknesses),
    ):
        with column.container(border=True, key=key):
            st.markdown(f"**{title}**")
            for label, value, delta in items:
                st.markdown(f"{label}: **{value:.0f}/100** ({delta:+.1f})")
    st.caption("Parantezdeki fark, özelliğin takımının kendi genel seviyesine göre ne kadar önde ya da geride olduğunu gösterir.")
    if profile.weak_zones:
        st.warning("Takviye isteyen bölgeler: " + plain("; ".join(profile.weak_zones)))

    players, zones = st.tabs(["En iyi oyuncular", "Bölge bölge durum"])
    with players:
        top = rated.head(11)
        st.dataframe(
            pd.DataFrame({
                "Oyuncu": top["name"], "Uyum": top["best_score"], **({"Yaş": top["age"]} if len(known_ages) else {}),
                "Mevki": top["best_position"].map(POSITION_LABELS),
                IN_POSSESSION: [ROLES[r].label(IP) for r in top["best_ip"]],
                OUT_OF_POSSESSION: [ROLES[r].label(OOP) for r in top["best_oop"]],
            }),
            hide_index=True, width="stretch", height=422, column_config={"Uyum": SCORE},
        )
    with zones:
        st.dataframe(profile.zones, hide_index=True, width="stretch",
                     column_config={"As Kalite": st.column_config.NumberColumn(format="%.0f")})


def lineup_table(tactic: Tactic) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Oyuncu": a.player if a.natural else f"{a.player} *",
                f"{IN_POSSESSION} yeri": a.position_label, f"{IN_POSSESSION} rolü": ROLES[a.ip_role].label(IP),
                f"{OUT_OF_POSSESSION} yeri": a.oop_label, f"{OUT_OF_POSSESSION} rolü": ROLES[a.oop_role].label(OOP),
                "Uyum": a.score,
            }
            for a in tactic.lineup
        ]
    )


def show_tactic(tactic: Tactic, title: str, raw: bytes, excluded: tuple[str, ...], stars: tuple[str, ...], wanted: Wanted,
                forced: Forced) -> None:
    slug = title.replace(" ", "-").lower()  # style.css'teki kutuların adı
    st.subheader(tactic.system.name)
    st.caption("Oyundaki Yeni Taktik Oluştur ekranında sırayla bunları seç:")
    steps = (
        ("1. Oyun Sistemi", tactic.system.name, tactic.system.english, tactic.system_short,
         f"{tactic.system.summary} {tactic.system_reason}"),
        ("2. Diziliş - Topa Sahipken", tactic.formation.name, tactic.formation.english, tactic.formation_short,
         tactic.formation_reason),
        ("3. Diziliş - Top Rakipteyken", tactic.oop_formation.name, tactic.oop_formation.english, tactic.oop_short,
         tactic.oop_reason),
        ("Zihniyet", tactic.mentality.value, tactic.mentality.english, tactic.mentality.short, tactic.mentality.reason),
    )
    for column, (label, value, _, short, _) in zip(st.container(key=f"setup-{slug}").columns(len(steps)), steps):
        column.metric(label, value)
        column.caption(plain(short))
    if tactic.warning:
        st.warning(plain(tactic.warning))
    weak = "".join(f"\n- **{plain(f'{w.position} (%{w.score:.0f}):')}** {plain(f'{w.player}. {w.reason}')}" for w in tactic.weak_spots)
    why, zones = st.columns([2, 3])
    with why.container(key=f"why-{slug}", height="stretch"):
        st.markdown("**Neden bu taktik?**")
        st.markdown(plain(tactic.rationale))
        if tactic.forced_note:
            st.markdown(f"**Kesin oynayanlar:** {plain(tactic.forced_note)}")
        if tactic.star_note:
            st.markdown(f"**Yıldızlar:** {plain(tactic.star_note)}")
    with zones.container(key=f"weak-{slug}", height="stretch"):
        st.markdown(f"**Zayıf bölgeler**\n{weak or chr(10) + 'Belirgin zayıf bölge yok.'}")
    with st.expander("Detaylar"):
        cols = st.columns(5)
        cols[0].metric("Toplam uyum", f"%{tactic.score:.0f}")
        cols[1].metric("İlk 11", f"%{tactic.xi_score:.0f}")
        cols[2].metric("Sisteme uygunluk", f"%{tactic.style_score:.0f}")
        cols[3].metric("Yedek kalitesi", f"%{tactic.depth_score:.0f}")
        cols[4].metric("Kadro derinliği", f"{tactic.depth_bonus:+.1f} puan",
                       help="Topa sahipkenki dizilişin kullandığı mevkilerde ilk 11 seviyesinde kaç oyuncun olduğuna göre eklenen "
                            "ya da düşülen puan. Toplam uyuma dahildir.")
        for label, value, english, _, reason in steps:
            st.markdown(f"**{label}: {plain(value)}** ({plain(english)})  \n{plain(reason)}")

    in_possession, out_of_possession, png = tactic_maps(tactic, title, raw, excluded, stars, wanted, forced)
    with st.container(key=f"frame-{slug}"):
        show_maps({IN_POSSESSION: in_possession, OUT_OF_POSSESSION: out_of_possession})
        st.caption("Halkanın dolu kısmı oyuncunun role uyumudur. Mavi halkalar zayıf bölgeleri gösterir.")
    st.download_button("Haritayı PNG indir", png, f"{title}_{tactic.system.name}.png".replace(" ", "_"), "image/png",
                       key=f"png-{title}")

    st.markdown("**İlk 11 ve oyunda seçeceğin roller**")
    st.dataframe(lineup_table(tactic), hide_index=True, width="stretch", height=422, column_config={
        "Oyuncu": st.column_config.Column(width=145),
        f"{IN_POSSESSION} yeri": st.column_config.Column(width=125), f"{IN_POSSESSION} rolü": st.column_config.Column(width=235),
        f"{OUT_OF_POSSESSION} yeri": st.column_config.Column(width=140),
        f"{OUT_OF_POSSESSION} rolü": st.column_config.Column(width=245),
        "Uyum": st.column_config.NumberColumn(format="%%%.0f", width=70),
    })
    if not all(a.natural for a in tactic.lineup):
        st.caption("\\* En az bir fazda doğal mevkisi dışında oynuyor; puanı buna göre düşürüldü.")
    with st.expander("Yedekler"):
        st.dataframe(
            pd.DataFrame([{"Mevki": a.position_label, "Oyuncu": a.player, "Rol": ROLES[a.ip_role].label(IP), "Uyum": a.score}
                          for a in tactic.bench]),
            hide_index=True, width="stretch", column_config={"Uyum": SCORE},
        )

    show_instructions(tactic, slug)


CARDS_PER_ROW = 5  # oyundaki menüyle aynı


def show_instructions(tactic: Tactic, slug: str) -> None:
    """Oyundaki Takım Talimatları menüsü: aynı sekmeler, aynı sırada kartlar, karta basınca bütün seçenekler."""
    st.markdown("**Takım Talimatları**")
    st.caption("Kartlar oyundaki menüyle aynı sırada. Bütün seçenekleri görmek için kartın altındaki düğmeye bas.")
    chosen = {item.key: item for item in tactic.instructions}
    for tab, phase in zip(st.tabs([IN_POSSESSION, OUT_OF_POSSESSION]), (IN_POSSESSION, OUT_OF_POSSESSION)):
        cards = [card for card in CARDS if card.phase == phase]
        with tab:
            for start in range(0, len(cards), CARDS_PER_ROW):
                for column, card in zip(st.columns(CARDS_PER_ROW), cards[start:start + CARDS_PER_ROW]):
                    with column.container(border=True, height="stretch", key=f"card-{slug}-{card.settings[0].key}"):
                        show_card(card, [chosen[setting.key] for setting in card.settings])


def show_card(card: Card, items: list[Instruction]) -> None:
    st.markdown(f":small[:gray[{plain(card.name)}]]")
    for item in items:
        label = f"{plain(item.setting.name)}: " if len(items) > 1 else ""
        st.markdown(f"{label}**{plain(item.option.name)}**")
    for item in items:
        if item.reason:
            st.caption(plain(item.reason))
    with st.popover("Hepsi", width="stretch"):
        st.caption(f"{plain(card.english)}: {plain(card.summary)}")
        for item in items:
            if len(items) > 1:
                st.markdown(f"**{plain(item.setting.name)}** ({plain(item.setting.english)})")
            st.markdown("\n".join(
                f"- {'✓ **' + plain(o.name) + '**' if o is item.option else plain(o.name)} :small[:gray[{plain(o.english)}]]"
                for o in item.setting.options.values()
            ))


def show_without_attributes(message: str, parsed: ParsedSquad) -> None:
    st.error(plain(message))
    st.subheader("Özellikleri içeren dosyayı alma")
    st.markdown(EXPORT_STEPS)
    st.caption("Adımlar FM27 Print Screen Export eklentisi içindir.")
    if parsed.unknown_headers:
        with st.expander("Dosyada tanınmayan sütunlar"):
            st.write(plain(", ".join(parsed.unknown_headers)))
    st.subheader("Bu dosyadan çıkan mevki derinliği")
    st.dataframe(zone_depth(parsed.df), hide_index=True, width="stretch")


def file_key(raw: bytes) -> str:
    """Kutuların anahtarı dosyaya bağlı: yeni kadro açılınca seçimler baştan başlar."""
    return hashlib.sha256(raw).hexdigest()[:12]


def pick_players(raw: bytes) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(kadro dışı kalanlar, hesapta ek puan alan yıldızlar)"""
    df = parse_squad(raw).df
    names = sorted(df["name"].unique())
    left, right = st.columns(2)
    excluded = left.multiselect("Kadro dışı (sakat, cezalı, satılık)", names, placeholder="Oyuncu seç")
    stars = right.multiselect(
        "Takımın yıldızları", names, default=find_stars(df), max_selections=MAX_STARS, placeholder="Oyuncu seç",
        key=f"stars-{file_key(raw)}",
        help="Yıldızlar, oynayabildikleri mevkilerde ilk 11 ve diziliş hesabında ek puan alır; plandaki uyum yüzdeleri değişmez. "
             "İstediğin oyuncuyu ekleyip çıkarabilirsin.",
    )
    right.caption(STARS_NOTE)
    return tuple(excluded), tuple(name for name in stars if name not in excluded)


def ask_forced(raw: bytes, key: str) -> list[tuple[str, str | None]]:
    """Kesin oynayacak oyuncular ve mevkileri; mevkisi henüz seçilmeyenin yeri None."""
    squad = parse_squad(raw).df.drop_duplicates("name").set_index("name")
    names = st.multiselect("Kesin oynamasını istediğiniz oyuncular (isteğe bağlı)", sorted(squad.index), max_selections=11,
                           placeholder="Oyuncu ara ya da seç", key=f"forced-{key}")
    forced = []
    for start in range(0, len(names), 3):
        for column, name in zip(st.columns(3), names[start:start + 3]):
            own = squad.at[name, "positions"]
            forced.append((name, column.selectbox(
                f"{plain(name)}: mevkisi", sorted(POSITION_LABELS, key=lambda p: p not in own), index=None,
                format_func=lambda p, own=own: POSITION_LABELS[p] + ("" if p in own else " (kendi mevkisi değil)"),
                placeholder="Mevki ara ya da seç", key=f"place-{key}-{name}")))
    if names:
        st.caption("Mevki, topa sahipkenki yeridir. Bu oyuncular uyumları düşük olsa da Plan A'nın ilk 11'inde o yerde oynar.")
    return forced


def ask_preferences(raw: bytes, excluded: tuple[str, ...]) -> tuple[bool, Wanted, Forced]:
    """(çıktılar gösterilsin mi, onaylanan dizilişler, onaylanan kesin oyuncular). Onaydan sonra cevap değişirse yeni onaya kadar eski çıktı kalır."""
    key = file_key(raw)
    with st.container(key="formations"):
        answer = st.radio("Oynamak istediğiniz herhangi bir diziliş var mı?", ("Evet", "Hayır"), index=None,
                          horizontal=True, key=f"ask-{key}")
        wanted: Wanted = None
        ready = answer == "Hayır"
        if answer == "Evet":
            picks = [
                column.selectbox(f"{phase} oynamak istediğiniz diziliş", options, index=None,
                                 format_func=lambda k: BY_KEY[k].name, placeholder="Diziliş ara ya da seç", key=f"{name}-{key}")
                for column, phase, options, name in zip(
                    st.columns(2), (IN_POSSESSION, OUT_OF_POSSESSION), (IP_FORMATIONS, OOP_FORMATIONS), ("ip", "oop"))
            ]
            ready = all(picks)
            wanted = (picks[0], picks[1]) if ready else None
            st.caption("Plan A bu dizilişlerle kurulur, uygulamanın kendi önerisi Plan B'de görünür.")
        elif ready:
            st.caption("Dizilişleri uygulama kadrona göre seçer.")
        picked = ask_forced(raw, key)
        forced: Forced = tuple((name, place) for name, place in picked if place)
        out = [name for name, _ in picked if name in excluded]
        problem = f"{', '.join(out)} kadro dışı listesinde. Önce oradan çıkar." if out else ""
        problem = problem or clash([place for _, place in forced], wanted[0] if wanted else None)
        if problem:
            st.warning(plain(problem))
        ready = ready and not problem and len(forced) == len(picked)
        if st.button("Onayla", type="primary", disabled=not ready, key=f"confirm-{key}"):
            st.session_state["confirmed"] = (key, wanted, forced)
        confirmed = st.session_state.get("confirmed")
        if not confirmed or confirmed[0] != key:
            return False, None, ()
        if not ready or confirmed[1:] != (wanted, forced):
            st.caption("Cevabın değişti. Aşağıdaki planlar son onayına ait; yenilemek için Onayla'ya bas.")
    return True, confirmed[1], tuple(pair for pair in confirmed[2] if pair[0] not in excluded)


def main() -> None:
    st.html(STYLE)
    st.title("FM27 Kadro ve Taktik Analizi")
    raw = sidebar()
    if raw is None:
        st.info("Soldan FM kadro dosyanı yükle ya da **Örnek Kadroyla Test Et** butonuna bas.")
        return
    try:
        excluded, stars = pick_players(raw)
        confirmed, wanted, forced = ask_preferences(raw, excluded)
        if not confirmed:
            return
        parsed, squad, rated, profile, (plan_a, plan_b) = analyse(raw, excluded, stars, wanted, forced)
    except MissingAttributesError as error:
        show_without_attributes(str(error), error.squad)
        return
    except (SquadParseError, ValueError) as error:
        st.error(plain(str(error)))
        return

    for warning in parsed.warnings:
        st.warning(plain(warning))
    if parsed.missing_attributes:
        st.warning(f"{len(parsed.missing_attributes)} özellik sütunu eksik. Puanlar yalnızca bulunan özelliklerle hesaplandı.")
    if parsed.missing_attributes or parsed.unknown_headers:
        with st.expander("Dosya notları"):
            if parsed.missing_attributes:
                st.write("Dosyada bulunamayan özellikler:", ", ".join(parsed.missing_attributes))
            if parsed.unknown_headers:
                st.write("Kullanılmayan sütunlar:", plain(", ".join(parsed.unknown_headers)))

    show_summary(squad, rated, profile)
    st.divider()
    asked = bool(wanted or forced)
    labels = ["Plan A (Senin Seçimin)" if asked else "Plan A (Ana Taktik)",
              "Plan B (Uygulamanın Önerisi)" if asked and not plan_a.agrees else "Plan B (Alternatif Taktik)"]
    if plan_a.agrees:
        st.info("Seçimlerin uygulamanın kendi önerisiyle aynı. Bu yüzden Plan B'de sıradaki en iyi alternatif var.")
    for tab, tactic, title in zip(st.tabs(labels), (plan_a, plan_b), ("Plan A", "Plan B")):
        with tab:
            show_tactic(tactic, title, raw, excluded, stars, wanted, forced)


main()
