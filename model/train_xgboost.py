import os
import sys
import logging
import pickle
from typing import Optional, Tuple
from colorama import Fore, Style, init
import pandas as pd
import clickhouse_connect
from xgboost import XGBClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix, roc_auc_score, f1_score

# === PARAMETERS ===
_MODEL_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.environ.get("LOG_FILE", os.path.join(_MODEL_DIR, "logs", "xgboost.log"))
MODEL_OUTPUT_PATH = os.environ.get("MODEL_OUTPUT_PATH", os.path.join(_MODEL_DIR, "fraud_xgboost.pkl"))
os.makedirs(os.path.join(_MODEL_DIR, "logs"), exist_ok=True)

CLICKHOUSE_HOST = os.environ.get("CLICKHOUSE_HOST", "localhost")
CLICKHOUSE_PORT = int(os.environ.get("CLICKHOUSE_PORT", "8123"))
CLICKHOUSE_USER = os.environ.get("CLICKHOUSE_USER", "default")
CLICKHOUSE_PASSWORD = os.environ.get("CLICKHOUSE_PASSWORD", "123456")
CLICKHOUSE_DATABASE = os.environ.get("CLICKHOUSE_DATABASE", "paysim_db")
VERBOSE = True

# Features used for training (must match mart_train_features columns)
FEATURE_COLS = [
    "step", "hour_of_day", "type_code", "amount",
    "diff_orig_balance", "diff_dest_balance", "is_dest_merchant"
]
TARGET_COL = "is_fraud"


# === SETUP ===
class Background_colors:
    RED = "\033[41m"
    GREEN = "\033[42m"
    YELLOW = "\033[43m"
    BLUE = "\033[44m"
    MAGENTA = "\033[45m"
    CYAN = "\033[46m"
    END = "\033[0m"


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename=LOG_FILE,
    filemode="a"
)
logger = logging.getLogger("xgboost_trainer")


def verbose_output(message: str) -> None:
    if VERBOSE:
        print(f"{message}{Background_colors.END}")


# === STEP 1: LOAD DATA FROM CLICKHOUSE ===
def load_data() -> Optional[pd.DataFrame]:
    try:
        client = clickhouse_connect.get_client(
            host=CLICKHOUSE_HOST, port=CLICKHOUSE_PORT,
            user=CLICKHOUSE_USER, password=CLICKHOUSE_PASSWORD,
            database=CLICKHOUSE_DATABASE
        )
        df = client.query_df("SELECT * FROM mart_train_features")
        verbose_output(f"{Background_colors.GREEN}[LOAD] Successfully loaded {len(df):,} rows from ClickHouse")
        logger.info(f"Loaded {len(df):,} rows from mart_train_features")

        fraud_count = df[TARGET_COL].sum()
        fraud_rate = fraud_count / len(df) * 100
        verbose_output(f"{Background_colors.CYAN}[INFO] Fraud transactions: {int(fraud_count):,} ({fraud_rate:.2f}%)")
        return df
    except Exception as e:
        verbose_output(f"{Background_colors.RED}[ERROR] Failed to load data: {e}")
        logger.error(f"Failed to load data: {e}")
        sys.exit(1)


# === STEP 2: PREPARE FEATURES ===
def prepare_features(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series]:
    try:
        X = df[FEATURE_COLS]
        y = df[TARGET_COL]
        verbose_output(f"{Background_colors.GREEN}[PREP] Features prepared: {list(FEATURE_COLS)}")
        logger.info("Features prepared successfully")
        return X, y
    except Exception as e:
        verbose_output(f"{Background_colors.RED}[ERROR] Failed to prepare features: {e}")
        logger.error(f"Failed to prepare features: {e}")
        sys.exit(1)


# === STEP 3: TRAIN MODEL ===
def train_model(X_train: pd.DataFrame, y_train: pd.Series) -> XGBClassifier:
    try:
        # scale_pos_weight handles class imbalance:
        # ratio = number of normal / number of fraud
        fraud_count = int(y_train.sum())
        normal_count = len(y_train) - fraud_count
        scale_pos_weight = normal_count / fraud_count if fraud_count > 0 else 1

        verbose_output(f"{Background_colors.BLUE}[TRAIN] Starting XGBoost training (scale_pos_weight={scale_pos_weight:.1f})...")

        model = XGBClassifier(
            n_estimators=100,
            max_depth=6,
            learning_rate=0.1,
            scale_pos_weight=scale_pos_weight,   # handle imbalanced dataset
            use_label_encoder=False,
            eval_metric="logloss",
            random_state=42,
            n_jobs=-1
        )
        model.fit(X_train, y_train)

        verbose_output(f"{Background_colors.GREEN}[TRAIN] Model trained successfully")
        logger.info("XGBoost model trained successfully")
        return model
    except Exception as e:
        verbose_output(f"{Background_colors.RED}[ERROR] Training failed: {e}")
        logger.error(f"Training failed: {e}")
        sys.exit(1)


# === STEP 4: EVALUATE MODEL ===
def evaluate_model(model: XGBClassifier, X_test: pd.DataFrame, y_test: pd.Series) -> None:
    try:
        y_pred = model.predict(X_test)
        y_prob = model.predict_proba(X_test)[:, 1]

        f1 = f1_score(y_test, y_pred)
        auc = roc_auc_score(y_test, y_prob)

        verbose_output(f"{Background_colors.YELLOW}[EVAL] ========== MODEL EVALUATION ==========")
        verbose_output(f"{Background_colors.YELLOW}[EVAL] F1-Score : {f1:.4f}")
        verbose_output(f"{Background_colors.YELLOW}[EVAL] ROC-AUC  : {auc:.4f}")
        verbose_output(f"{Background_colors.YELLOW}[EVAL] Confusion Matrix:")
        print(confusion_matrix(y_test, y_pred))
        verbose_output(f"{Background_colors.YELLOW}[EVAL] Classification Report:")
        print(classification_report(y_test, y_pred, target_names=["Normal", "Fraud"]))

        logger.info(f"Evaluation — F1: {f1:.4f} | AUC: {auc:.4f}")
    except Exception as e:
        verbose_output(f"{Background_colors.RED}[ERROR] Evaluation failed: {e}")
        logger.error(f"Evaluation failed: {e}")


# === STEP 5: SAVE MODEL ===
def save_model(model: XGBClassifier, path: str) -> None:
    try:
        with open(path, "wb") as f:
            pickle.dump(model, f)
        verbose_output(f"{Background_colors.GREEN}[SAVE] Model saved to: {path}")
        logger.info(f"Model saved to {path}")
    except Exception as e:
        verbose_output(f"{Background_colors.RED}[ERROR] Failed to save model: {e}")
        logger.error(f"Failed to save model: {e}")
        sys.exit(1)


# === MAIN ===
def main() -> None:
    verbose_output(f"{Background_colors.MAGENTA}[START] ===== XGBoost Fraud Detection Training =====")

    # Load data from ClickHouse
    df = load_data()

    # Prepare features and target
    X, y = prepare_features(df)

    # Split into train / test sets (80/20, stratified to preserve fraud ratio)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    verbose_output(f"{Background_colors.CYAN}[SPLIT] Train size: {len(X_train):,} | Test size: {len(X_test):,}")

    # Train the model
    model = train_model(X_train, y_train)

    # Evaluate performance
    evaluate_model(model, X_test, y_test)

    # Save the trained model as a .pkl file
    save_model(model, MODEL_OUTPUT_PATH)

    verbose_output(f"{Background_colors.MAGENTA}[DONE] ===== Training complete =====")


if __name__ == "__main__":
    main()
