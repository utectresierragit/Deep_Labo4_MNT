from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

RUTA_CSV = Path("resultados_lab4") / "metricas" / "dev_test_public_todas_estrategias.csv"

# Carpeta donde se guardarán las métricas y las gráficas
CARPETA_SALIDA = Path("resultados_analisis")
CARPETA_GRAFICOS = CARPETA_SALIDA / "graficos"

CARPETA_SALIDA.mkdir(parents=True, exist_ok=True)
CARPETA_GRAFICOS.mkdir(parents=True, exist_ok=True)


def cargar_datos(ruta_csv: Path) -> pd.DataFrame:
    """
    Carga el CSV con los resultados de todas las estrategias y splits.
    """
    df = pd.read_csv(ruta_csv)

    # Comprobaciones mínimas
    columnas_necesarias = {"split", "estrategia", "ticket_id"}
    faltan = columnas_necesarias - set(df.columns)
    if faltan:
        raise ValueError(f"Faltan columnas obligatorias en el CSV: {faltan}")

    return df



def calcular_metricas_por_split_estrategia(df: pd.DataFrame) -> pd.DataFrame:


    # Todas las columnas de flags booleanos (raw y corr)
    ok_corr_cols = [c for c in df.columns if c.endswith("_ok_corr")]
    ok_raw_cols = [c for c in df.columns if c.endswith("_ok_raw")]

    if not ok_corr_cols:
        raise ValueError("No se encontraron columnas *_ok_corr en el CSV.")
    if not ok_raw_cols:
        print("⚠ AVISO: No se encontraron columnas *_ok_raw. Solo se usará *_ok_corr.")

    # Columnas de coste (si existen)
    cols_coste = []
    if "num_llamadas_llm" in df.columns:
        cols_coste.append("num_llamadas_llm")
    if "tiempo_segundos" in df.columns:
        cols_coste.append("tiempo_segundos")

    # Armamos el diccionario de agregaciones
    agg_dict = {col: "mean" for col in ok_corr_cols + ok_raw_cols}
    for col in cols_coste:
        agg_dict[col] = "mean"

    # Agrupamos por split y estrategia
    grp = df.groupby(["split", "estrategia"], as_index=False).agg(agg_dict)

    # Accuracy global promedio por estrategia y split
    # - Promedio de todos los *_ok_corr
    grp["accuracy_media_corr"] = grp[ok_corr_cols].mean(axis=1)
    # - Promedio de todos los *_ok_raw (si existen)
    if ok_raw_cols:
        grp["accuracy_media_raw"] = grp[ok_raw_cols].mean(axis=1)
    else:
        grp["accuracy_media_raw"] = None

    # Para que sea más legible, convertimos a porcentaje (0–1 → 0–100)
    for col in ok_corr_cols + ok_raw_cols + ["accuracy_media_corr", "accuracy_media_raw"]:
        if col in grp.columns and grp[col].notna().any():
            grp[col] = grp[col] * 100.0

    # Guardamos un CSV resumen
    ruta_resumen = CARPETA_SALIDA / "metrics_resumen.csv"
    grp.to_csv(ruta_resumen, index=False)
    print(f"[OK] Métricas agregadas guardadas en: {ruta_resumen}")

    return grp, ok_corr_cols, ok_raw_cols


def generar_tabla_campos_corr(grp: pd.DataFrame, ok_corr_cols: list) -> pd.DataFrame:

    df_campos = grp.melt(
        id_vars=["split", "estrategia"],
        value_vars=ok_corr_cols,
        var_name="campo",
        value_name="accuracy_corr"
    )

    # Quitamos el sufijo _ok_corr del nombre de campo para que se vea más limpio
    df_campos["campo"] = df_campos["campo"].str.replace("_ok_corr", "", regex=False)

    ruta_campos = CARPETA_SALIDA / "metrics_por_campo_corr.csv"
    df_campos.to_csv(ruta_campos, index=False)
    print(f"[OK] Métricas por campo (corr) guardadas en: {ruta_campos}")

    return df_campos



def graficar_accuracy_global_por_split(grp: pd.DataFrame) -> None:

    splits = sorted(grp["split"].unique())

    for split in splits:
        df_split = grp[grp["split"] == split].copy()
        df_split = df_split.sort_values("estrategia")

        estrategias = df_split["estrategia"].tolist()
        x = range(len(estrategias))

        fig, ax = plt.subplots(figsize=(10, 6))

        ancho = 0.35  # separación entre barras

        # Barras de accuracy promedio corregido
        ax.bar(
            [i - ancho / 2 for i in x],
            df_split["accuracy_media_corr"],
            width=ancho,
            label="Accuracy media CORR (%)"
        )

        # Barras de accuracy promedio sin corregir (si existe)
        if "accuracy_media_raw" in df_split.columns and df_split["accuracy_media_raw"].notna().any():
            ax.bar(
                [i + ancho / 2 for i in x],
                df_split["accuracy_media_raw"],
                width=ancho,
                label="Accuracy media RAW (%)",
                alpha=0.7
            )

        ax.set_title(f"Accuracy global promedio por estrategia ({split})")
        ax.set_xlabel("Estrategia")
        ax.set_ylabel("Accuracy (%)")
        ax.set_xticks(list(x))
        ax.set_xticklabels(estrategias, rotation=45, ha="right")
        ax.set_ylim(0, 105)
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        ax.legend()

        fig.tight_layout()
        ruta_fig = CARPETA_GRAFICOS / f"accuracy_global_por_split_{split}.png"
        fig.savefig(ruta_fig, dpi=150)
        plt.close(fig)

        print(f"[OK] Gráfico guardado: {ruta_fig}")


def graficar_accuracy_campos_por_split(df_campos: pd.DataFrame) -> None:

    splits = sorted(df_campos["split"].unique())

    for split in splits:
        df_s = df_campos[df_campos["split"] == split].copy()
        estrategias = sorted(df_s["estrategia"].unique())
        campos = sorted(df_s["campo"].unique())

        x = range(len(estrategias))
        num_campos = len(campos)
        if num_campos == 0:
            continue

        ancho_total = 0.8
        ancho = ancho_total / num_campos  # ancho de cada barra dentro del grupo

        fig, ax = plt.subplots(figsize=(12, 6))

        for idx_campo, campo in enumerate(campos):
            df_campo = df_s[df_s["campo"] == campo].set_index("estrategia")
            # Nos aseguramos de seguir el orden de 'estrategias'
            vals = [df_campo.loc[e, "accuracy_corr"] for e in estrategias]

            pos = [i - ancho_total / 2 + idx_campo * ancho + ancho / 2 for i in x]

            ax.bar(
                pos,
                vals,
                width=ancho,
                label=campo
            )

        ax.set_title(f"Accuracy por campo (CORR) por estrategia ({split})")
        ax.set_xlabel("Estrategia")
        ax.set_ylabel("Accuracy (%)")
        ax.set_xticks(list(x))
        ax.set_xticklabels(estrategias, rotation=45, ha="right")
        ax.set_ylim(0, 105)
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        ax.legend(title="Campo", bbox_to_anchor=(1.05, 1), loc="upper left")

        fig.tight_layout()
        ruta_fig = CARPETA_GRAFICOS / f"accuracy_campos_por_split_{split}.png"
        fig.savefig(ruta_fig, dpi=150)
        plt.close(fig)

        print(f"[OK] Gráfico por campos guardado: {ruta_fig}")



def graficar_coste_por_split(grp: pd.DataFrame) -> None:

    cols_coste = [c for c in ["num_llamadas_llm", "tiempo_segundos"] if c in grp.columns]
    if not cols_coste:
        print("No se encontraron columnas de coste para graficar.")
        return

    splits = sorted(grp["split"].unique())

    for col in cols_coste:
        for split in splits:
            df_s = grp[grp["split"] == split].copy()
            df_s = df_s.sort_values("estrategia")

            x = range(len(df_s))
            estrategias = df_s["estrategia"].tolist()
            vals = df_s[col].tolist()

            fig, ax = plt.subplots(figsize=(10, 5))
            ax.bar(x, vals)
            ax.set_title(f"{col} medio por estrategia ({split})")
            ax.set_xlabel("Estrategia")
            ax.set_ylabel(f"{col} (media)")
            ax.set_xticks(list(x))
            ax.set_xticklabels(estrategias, rotation=45, ha="right")
            ax.grid(axis="y", linestyle="--", alpha=0.3)

            fig.tight_layout()
            ruta_fig = CARPETA_GRAFICOS / f"{col}_por_split_{split}.png"
            fig.savefig(ruta_fig, dpi=150)
            plt.close(fig)

            print(f"[OK] Gráfico de coste guardado: {ruta_fig}")

print(f"Cargando datos desde: {RUTA_CSV}")
df = cargar_datos(RUTA_CSV)

print("Calculando métricas por split y estrategia...")
grp, ok_corr_cols, ok_raw_cols = calcular_metricas_por_split_estrategia(df)

print("Generando tabla por campo (solo *_ok_corr)...")
df_campos = generar_tabla_campos_corr(grp, ok_corr_cols)

print("Generando gráficas de accuracy global...")
graficar_accuracy_global_por_split(grp)

print("Generando gráficas de accuracy por campo...")
graficar_accuracy_campos_por_split(df_campos)

print("Generando gráficas de coste (si hay columnas)...")
graficar_coste_por_split(grp)

print("\n[FIN] Análisis completado.")