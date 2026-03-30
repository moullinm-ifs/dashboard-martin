import pandas as pd
import os
import shutil
import tempfile
from datetime import datetime

DATA_PATH     = "data/BDD.xlsx"
REQUESTS_PATH = "data/demandes.xlsx"
DATE_COLS     = ["Première MADU projet", "MES PFM1"]

# Colonnes de la BDD (dans l'ordre d'affichage)
ALL_COLUMNS = [
    "CRPT", "Poste", "Nom de projet", "RUO", "Programme industrielle",
    "Sous-politique", "Etude tension haute", "Type de BIS", "Huile/Air",
    "Insonorisée", "Première MADU projet", "Première MEC projet",
    "MES PFM1", "Confiance Besoin", "Confiance MADU", "Affectation PLQF",
]

# Valeurs connues par colonne (pour aider l'utilisateur)
COLUMN_OPTIONS = {
    "CRPT": ["Nantes", "Marseille", "Toulouse", "Nancy", "Lyon", "Paris", "Lille"],
    "Programme industrielle": ["SEPT", "POCC", "S3R", "LALS", "stock", "racco", "DPMI"],
    "Sous-politique": ["DR1", "R5C", "DR3", "RU5", "DR6", "DR1-accel", "DR1 rég"],
    "Etude tension haute": ["V1", "V2", "V3", "V3 Compléments"],
    "Type de BIS": ["245-95", "21-64", "63-30", "63-15", "245-200 Regl",
                    "90-30", "400-126", "420-300 reg"],
    "Huile/Air": ["huile", "air"],
    "Insonorisée": ["0", "1"],
    "Affectation PLQF": ["Siemens", "BEST", "GE", "HITACHI PSEM",
                         "Hitachi C", "Hitachi L", "TRENCH"],
}


def load_data():
    df = pd.read_excel(DATA_PATH, dtype=str)
    for col in DATE_COLS:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce", dayfirst=True)
    df["__id__"] = range(len(df))
    return df


def _safe_save_excel(df: pd.DataFrame, target_path: str):
    """
    Écrit dans un fichier temporaire puis remplace l'original.
    Évite les PermissionError quand le fichier est ouvert dans Excel.
    En cas d'échec du remplacement (ex : fichier toujours verrouillé),
    sauvegarde à côté sous le nom target_path + '.tmp.xlsx' et lève
    une exception explicite.
    """
    dir_name = os.path.dirname(os.path.abspath(target_path))
    # Écriture dans un fichier temporaire dans le même dossier
    fd, tmp_path = tempfile.mkstemp(suffix=".xlsx", dir=dir_name)
    os.close(fd)
    try:
        df.to_excel(tmp_path, index=False)
    except Exception as e:
        os.remove(tmp_path)
        raise RuntimeError(f"Impossible d'écrire le fichier temporaire : {e}") from e

    # Remplacement atomique
    try:
        shutil.move(tmp_path, target_path)
    except PermissionError:
        # Le fichier cible est encore verrouillé : on laisse le .tmp.xlsx
        # à côté pour ne pas perdre les données
        fallback = target_path.replace(".xlsx", "_SAUVEGARDE.xlsx")
        shutil.move(tmp_path, fallback)
        raise PermissionError(
            f"Le fichier '{target_path}' est verrouillé (probablement ouvert dans Excel).\n"
            f"Les données ont été sauvegardées dans '{fallback}'.\n"
            f"Fermez le fichier Excel puis relancez l'opération, "
            f"ou renommez manuellement '{fallback}' en '{os.path.basename(target_path)}'."
        )


def save_data(df: pd.DataFrame):
    df_save = df.drop(columns=["__id__"], errors="ignore")
    _safe_save_excel(df_save, DATA_PATH)


def load_requests():
    if not os.path.exists(REQUESTS_PATH):
        return pd.DataFrame(columns=[
            "id_demande", "type", "id_ligne", "details_ligne",
            "description", "date_demande", "statut",
        ])
    return pd.read_excel(REQUESTS_PATH, dtype=str)


def save_requests(df: pd.DataFrame):
    _safe_save_excel(df, REQUESTS_PATH)


def add_request(type_demande: str, id_ligne, details_ligne: str, description: str):
    df = load_requests()
    new_id = len(df) + 1
    new_row = {
        "id_demande":    str(new_id),
        "type":          type_demande,
        "id_ligne":      str(id_ligne),
        "details_ligne": details_ligne,
        "description":   description,
        "date_demande":  datetime.now().strftime("%Y-%m-%d %H:%M"),
        "statut":        "En attente",
    }
    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    save_requests(df)


def apply_modification(id_ligne: int, description: str, df_data: pd.DataFrame):
    """Parse 'Colonne: valeur' lines from description and apply them."""
    for line in description.split("\n"):
        if ":" in line:
            col, val = line.split(":", 1)
            col, val = col.strip(), val.strip()
            if col in df_data.columns:
                df_data.loc[df_data["__id__"] == id_ligne, col] = val
    return df_data


def apply_addition(description: str, df_data: pd.DataFrame):
    """Parse 'Colonne: valeur' lines and append a new row to df_data."""
    new_row = {col: None for col in ALL_COLUMNS}
    for line in description.split("\n"):
        if ":" in line:
            col, val = line.split(":", 1)
            col, val = col.strip(), val.strip()
            if col in new_row:
                new_row[col] = val
    new_row["__id__"] = int(df_data["__id__"].max()) + 1 if len(df_data) > 0 else 0
    df_data = pd.concat([df_data, pd.DataFrame([new_row])], ignore_index=True)
    return df_data
