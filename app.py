"""FM27 Kadro ve Taktik Analizi: Streamlit arayüzü."""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
import streamlit as st

from src.analyzer import rate_players, team_profile, zone_depth
from src.exports import latest_export
from src.parser import MissingAttributesError, ParsedSquad, SquadParseError, parse_squad
from src.roles_config import POSITION_LABELS, ROLES, fm27_roles
from src.tactic_engine import IN_POSSESSION, OUT_OF_POSSESSION, TRANSITION, Tactic, choose_tactics
from src.visualizer import draw_tactic

SAMPLE = Path(__file__).parent / "data" / "sample_squad.html"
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
SCORE = st.column_config.NumberColumn("Uyum", format="%%%.0f", width="small")

st.set_page_config(page_title="FM27 Kadro ve Taktik Analizi", page_icon="⚽", layout="wide")


@st.cache_data(show_spinner="Kadro inceleniyor...", max_entries=8)
def analyse(raw: bytes, excluded: tuple[str, ...]):
    parsed = parse_squad(raw)
    squad = parsed.df[~parsed.df["name"].isin(excluded)].reset_index(drop=True)
    profile = team_profile(squad)
    return parsed, squad, rate_players(squad), profile, choose_tactics(squad, profile)


@st.cache_data(show_spinner=False, max_entries=16)
def tactic_png(_tactic: Tactic, title: str, raw: bytes, excluded: tuple[str, ...]) -> bytes:
    buffer = io.BytesIO()
    draw_tactic(_tactic, title).savefig(buffer, format="png", dpi=150, facecolor="#0E1512")
    return buffer.getvalue()


def sidebar() -> bytes | None:
    with st.sidebar:
        st.header("Kadro dosyası")
        upload = st.file_uploader("FM HTML kadro dosyası", type=["html", "htm", "rtf"], key="upload")
        upload_id = upload.file_id if upload else ""
        # Butonla açılan kadro, yeni bir dosya yüklenene kadar geçerlidir.
        if export := latest_export():
            if st.button("Oyundan Son Kadroyu Al", type="primary", width="stretch"):
                st.session_state["picked"] = (upload_id, export.name, export.read_bytes())
            st.caption(f"En yeni dosya: {export.name}")
        if st.button("Örnek Kadroyla Test Et", width="stretch"):
            st.session_state["picked"] = (upload_id, "Örnek kadro", SAMPLE.read_bytes())
        st.caption(
            "FM27'de yerleşik HTML dışa aktarma yok. FM24 düzeninde HTML veren topluluk "
            "eklentisinin kurulumu README'de."
        )
        picked = st.session_state.get("picked")
        if picked and picked[0] == upload_id:
            st.success(f"Açık olan: {picked[1]}")
            return picked[2]
    return upload.getvalue() if upload else None


def show_summary(squad: pd.DataFrame, rated: pd.DataFrame, profile) -> None:
    st.subheader("Kadro Özeti")
    cols = st.columns(4)
    cols[0].metric("Toplam oyuncu", len(squad))
    known_ages = squad.loc[squad["age"] > 0, "age"]
    cols[1].metric("Yaş ortalaması", f"{known_ages.mean():.1f}" if len(known_ages) else "-")
    cols[2].metric("En iyi 11 ortalaması", f"%{rated['best_score'].head(11).mean():.0f}")
    cols[3].metric("En iyi oyuncu", rated.at[0, "name"])

    left, right = st.columns(2)
    for column, title, items in (
        (left, "En Güçlü 3 Özellik", profile.strengths),
        (right, "Zayıf Kalan Özellikler", profile.weaknesses),
    ):
        with column.container(border=True):
            st.markdown(f"**{title}**")
            for label, value, delta in items:
                st.markdown(f"{label}: **{value:.0f}/100** ({delta:+.1f})")
    st.caption("Parantezdeki fark, özelliğin takımının kendi genel seviyesine göre ne kadar önde ya da geride olduğunu gösterir.")
    if profile.weak_zones:
        st.warning("Takviye isteyen bölgeler: " + "; ".join(profile.weak_zones))

    left, right = st.columns([4, 3])
    with left:
        st.markdown("**En iyi oyuncular**")
        top = rated.head(11)
        st.dataframe(
            pd.DataFrame({
                "Oyuncu": top["name"], "Uyum": top["best_score"], **({"Yaş": top["age"]} if len(known_ages) else {}),
                "Mevki": top["best_position"].map(POSITION_LABELS),
                "En İyi Rol": [f"{ROLES[r].name} ({d})" for r, d in zip(top["best_role"], top["best_duty"])],
            }),
            hide_index=True, width="stretch", height=422, column_config={"Uyum": SCORE},
        )
    with right:
        st.markdown("**Bölge bölge durum**")
        st.dataframe(profile.zones, hide_index=True, width="stretch",
                     column_config={"As Kalite": st.column_config.NumberColumn(format="%.0f")})


def lineup_table(tactic: Tactic) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Mevki": a.position_label, "Oyuncu": a.player if a.natural else f"{a.player} *",
                "Uyum": a.score, "Rol (Görev)": f"{a.role} ({a.duty})",
            }
            for a in tactic.lineup
        ]
    )


def game_roles_table(tactic: Tactic) -> pd.DataFrame:
    """Rol/görev ikililerinin FM27'deki ikili rol karşılıkları."""
    return pd.DataFrame(
        [
            {"Oyuncu": a.player, "Topa Sahipken": in_possession, "Top Rakipteyken": out}
            for a in tactic.lineup
            for in_possession, out in [fm27_roles(a.role_key, a.duty, a.slot.position)]
        ]
    )


def show_tactic(tactic: Tactic, title: str, raw: bytes, excluded: tuple[str, ...]) -> None:
    formation = tactic.formation
    st.subheader(f"{formation.shape} {formation.title}")
    cols = st.columns(4)
    cols[0].metric("Toplam uyum", f"%{tactic.score:.0f}")
    cols[1].metric("İlk 11", f"%{tactic.xi_score:.0f}")
    cols[2].metric("Tarza uygunluk", f"%{tactic.style_score:.0f}")
    cols[3].metric("Yedek kalitesi", f"%{tactic.depth_score:.0f}")
    st.info(f"**Neden bu taktik?** {tactic.rationale}")

    left, right = st.columns(2)
    with left:
        png = tactic_png(tactic, title, raw, excluded)
        st.image(png, width="stretch")
        st.download_button("Haritayı PNG indir", png, f"{title}_{formation.shape}.png".replace(" ", "_"), "image/png",
                           key=f"png-{title}")
    with right:
        st.markdown("**İlk 11**")
        table = lineup_table(tactic)
        st.dataframe(table, hide_index=True, width="stretch", height=422, column_config={"Uyum": SCORE})
        if not all(a.natural for a in tactic.lineup):
            st.caption("* Doğal mevkisi dışında oynuyor; puanı buna göre düşürüldü.")
        st.markdown("**FM27'de seçeceğin roller**")
        st.dataframe(game_roles_table(tactic), hide_index=True, width="stretch", height=422)
        st.caption("FM26'dan beri oyunda görev seçimi yok; bunlar yukarıdaki rol ve görevin en yakın karşılıkları.")
        with st.expander("Yedekler"):
            st.dataframe(
                pd.DataFrame([{"Mevki": a.position_label, "Oyuncu": a.player, "Rol": a.role, "Uyum": a.score}
                              for a in tactic.bench]),
                hide_index=True, width="stretch", column_config={"Uyum": SCORE},
            )

    st.markdown("**Takım Talimatları**")
    for column, phase in zip(st.columns(3), (IN_POSSESSION, TRANSITION, OUT_OF_POSSESSION)):
        with column.container(border=True, height="stretch"):
            st.markdown(f"**{phase}**")
            for item in (i for i in tactic.instructions if i.phase == phase):
                st.markdown(f"{item.name}: **{item.value}**")
                st.caption(item.english + (f"  \nKadroya göre ayarlandı: {item.reason}" if item.reason else ""))


def show_without_attributes(message: str, parsed: ParsedSquad) -> None:
    st.error(message)
    st.subheader("Özellikleri içeren dosyayı alma")
    st.markdown(EXPORT_STEPS)
    st.caption("Adımlar FM27 Print Screen Export eklentisi içindir.")
    if parsed.unknown_headers:
        with st.expander("Dosyada tanınmayan sütunlar"):
            st.write(", ".join(parsed.unknown_headers))
    st.subheader("Bu dosyadan çıkan mevki derinliği")
    st.dataframe(zone_depth(parsed.df), hide_index=True, width="stretch")


def main() -> None:
    st.title("FM27 Kadro ve Taktik Analizi")
    raw = sidebar()
    if raw is None:
        st.info("Soldan FM kadro dosyanı yükle ya da **Örnek Kadroyla Test Et** butonuna bas.")
        return
    try:
        names = sorted(parse_squad(raw).df["name"].unique())
        excluded = tuple(st.multiselect("Kadro dışı (sakat, cezalı, satılık)", names, placeholder="Oyuncu seç"))
        parsed, squad, rated, profile, (plan_a, plan_b) = analyse(raw, excluded)
    except MissingAttributesError as error:
        show_without_attributes(str(error), error.squad)
        return
    except (SquadParseError, ValueError) as error:
        st.error(str(error))
        return

    for warning in parsed.warnings:
        st.warning(warning)
    if parsed.missing_attributes:
        st.warning(f"{len(parsed.missing_attributes)} özellik sütunu eksik. Puanlar yalnızca bulunan özelliklerle hesaplandı.")
    if parsed.missing_attributes or parsed.unknown_headers:
        with st.expander("Dosya notları"):
            if parsed.missing_attributes:
                st.write("Dosyada bulunamayan özellikler:", ", ".join(parsed.missing_attributes))
            if parsed.unknown_headers:
                st.write("Kullanılmayan sütunlar:", ", ".join(parsed.unknown_headers))

    show_summary(squad, rated, profile)
    st.divider()
    for tab, tactic, title in zip(
        st.tabs(["Plan A (Ana Taktik)", "Plan B (Alternatif Taktik)"]), (plan_a, plan_b), ("Plan A", "Plan B")
    ):
        with tab:
            show_tactic(tactic, title, raw, excluded)


main()
