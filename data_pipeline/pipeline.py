
"""Point d'entrée du pipeline de mobilité urbaine."""

import argparse
import logging
import time
from pathlib import Path

from data_pipeline.extract import extract_data
from data_pipeline.clean import clean_vehicles
from data_pipeline.load_postgres import load_postgres

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "data" / "processed"


def run_pipeline(store_postgres=False):
    """Exécute un cycle de collecte et de transformation."""

    vehicles, weather = extract_data()

    df = clean_vehicles(vehicles, weather)

    if df.empty:
        raise ValueError("Aucun véhicule valide après nettoyage.")

    if store_postgres:
        load_postgres(df)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_file = OUTPUT_DIR / "vehicles.csv"
    temporary_file = OUTPUT_DIR / "vehicles.tmp"

    df.to_csv(temporary_file, index=False)
    temporary_file.replace(output_file)

    total = len(df)
    available = int(df["is_available"].eq(True).sum())
    critical = int(df["battery_percent"].lt(20).sum())
    disabled = int(df["is_disabled"].eq(True).sum())
    reserved = int(df["is_reserved"].eq(True).sum())

    logger.info("========== RESULTATS ETL ==========")
    logger.info("Véhicules bruts : %s", len(vehicles))
    logger.info("Véhicules nettoyés : %s", total)
    logger.info("Lignes rejetées ou doublons : %s", len(vehicles) - total)
    logger.info("Disponibles : %s", available)
    logger.info("Batteries critiques : %s", critical)
    logger.info("Désactivés : %s", disabled)
    logger.info("Réservés : %s", reserved)
    logger.info(
        "Batterie moyenne : %.2f %%",
        df["battery_percent"].mean(),
    )
    logger.info(
        "Autonomie moyenne : %.2f km",
        df["range_km"].mean(),
    )
    logger.info("Fichier généré : %s", output_file)

    return df


def main():
    """Lance le pipeline une fois ou périodiquement."""

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--loop",
        action="store_true",
        help="Active la collecte périodique",
    )

    parser.add_argument(
        "--interval",
        type=int,
        default=300,
        help="Intervalle en secondes",
    )

    parser.add_argument(
        "--postgres",
        action="store_true",
        help="Enregistre les données dans PostgreSQL",
    )
    
    
    args = parser.parse_args()

    if args.interval <= 0:
        parser.error("L'intervalle doit être positif.")

    while True:
        try:
            if args.postgres:
                run_pipeline(store_postgres=True)
            else:
                run_pipeline()

        except Exception:
            logger.exception("Échec du pipeline ETL")

            if not args.loop:
                return 1

        if not args.loop:
            return 0

        logger.info(
            "Prochaine collecte dans %s secondes",
            args.interval,
        )

        time.sleep(args.interval)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        logger.info("Pipeline arrêté manuellement.")
