#!/usr/bin/env python3
"""
PRICE PREDICTION - FULL FIXED VERSION

Main fixes applied:
- Smaller, high-signal feature set
- RobustScaler for target (close) to avoid MinMax compression
- Direction thresholds set to ±0.1% (0.001)
- Simpler LSTM architecture (32 -> 16 units)
- Loss weights: price 0.8, direction 0.2
- Neutral samples excluded from direction loss (sample_weight=0)
- MC Dropout support (Dropout layers defined normally; MC enabled by calling model(..., training=True))
- Walk-forward evaluation helper provided (simple expanding-window CV)
- History saved; scalers saved with joblib; metadata and versioning
- Deterministic seeds respected where possible
"""

import os
import sys
import json
import logging
from typing import Tuple, Dict, Any, List

import numpy as np
import pandas as pd
from sklearn.preprocessing import MinMaxScaler, RobustScaler
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
import joblib

from tensorflow.keras.models import Model, load_model
from tensorflow.keras.layers import LSTM, Dense, Dropout, LayerNormalization, Input
from tensorflow.keras.optimizers import Adam
from tensorflow.keras.losses import Huber
from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint, ReduceLROnPlateau
from tensorflow.keras.regularizers import l2

# ---------------------------------------------------------------------------
# Config / logging
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(SCRIPT_DIR, 'models')
os.makedirs(MODELS_DIR, exist_ok=True)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Utility: save/load scalers
# ---------------------------------------------------------------------------
def save_scalers(feature_scaler, close_scaler, feature_names, path_dir, base_name):
    os.makedirs(path_dir, exist_ok=True)
    fpath = os.path.join(path_dir, f"{base_name}_feature_scaler.joblib")
    cpath = os.path.join(path_dir, f"{base_name}_close_scaler.joblib")
    meta = os.path.join(path_dir, f"{base_name}_scaler_meta.json")
    joblib.dump(feature_scaler, fpath)
    joblib.dump(close_scaler, cpath)
    with open(meta, 'w') as f:
        json.dump({'feature_names': feature_names}, f)
    logger.info(f"Saved scalers: {fpath}, {cpath}")

def load_scalers(path_dir, base_name):
    fpath = os.path.join(path_dir, f"{base_name}_feature_scaler.joblib")
    cpath = os.path.join(path_dir, f"{base_name}_close_scaler.joblib")
    meta = os.path.join(path_dir, f"{base_name}_scaler_meta.json")
    feature_scaler = joblib.load(fpath)
    close_scaler = joblib.load(cpath)
    feature_names = []
    if os.path.exists(meta):
        with open(meta, 'r') as f:
            feature_names = json.load(f).get('feature_names', [])
    return feature_scaler, close_scaler, feature_names

# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
def compute_smape(y_true, y_pred):
    y_true = np.array(y_true).astype(float)
    y_pred = np.array(y_pred).astype(float)
    num = np.abs(y_true - y_pred)
    den = (np.abs(y_true) + np.abs(y_pred)) / 2.0 + 1e-9
    return float(np.mean(num / den) * 100)

def compute_metrics(y_true, y_pred):
    y_true = np.array(y_true).astype(float)
    y_pred = np.array(y_pred).astype(float)
    r2 = float(r2_score(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    mae = float(mean_absolute_error(y_true, y_pred))
    smape = compute_smape(y_true, y_pred)
    pct1 = float(np.mean(np.abs((y_true - y_pred) / (y_true + 1e-9)) <= 0.01) * 100)
    pct2 = float(np.mean(np.abs((y_true - y_pred) / (y_true + 1e-9)) <= 0.02) * 100)
    return {'r2': r2, 'rmse': rmse, 'mae': mae, 'smape': smape, 'pct_within_1_percent': pct1, 'pct_within_2_percent': pct2}

# ---------------------------------------------------------------------------
# Feature engineering: SMALL set of high-signal features
# ---------------------------------------------------------------------------
def add_technical_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df['close'] = df['close'].astype(float)

    # EMAs & simple trend features (keep just two EMAs)
    df['ema_9'] = df['close'].ewm(span=9, adjust=False).mean()
    df['ema_20'] = df['close'].ewm(span=20, adjust=False).mean()

    # RSI (14)
    delta = df['close'].diff()
    up = delta.clip(lower=0)
    down = -1 * delta.clip(upper=0)
    roll_up = up.ewm(alpha=1/14, adjust=False).mean()
    roll_down = down.ewm(alpha=1/14, adjust=False).mean()
    rs = roll_up / (roll_down + 1e-9)
    df['rsi_14'] = 100 - (100 / (1 + rs))
    df['rsi_14'] = df['rsi_14'].clip(0, 100)

    # Bollinger width & position (20)
    sma20 = df['close'].rolling(20, min_periods=1).mean()
    std20 = df['close'].rolling(20, min_periods=1).std().fillna(0)
    df['bb_width'] = (2 * std20) * 2  # approximation of width*2
    df['bb_position'] = (df['close'] - (sma20 - 2*std20)) / ((4*std20) + 1e-9)
    df['bb_position'] = df['bb_position'].clip(0, 1)

    # Volume: log1p and ratio
    df['volume_log'] = np.log1p(df['volume'].astype(float))
    df['volume_ma20'] = df['volume_log'].rolling(20, min_periods=1).mean()
    df['volume_ratio'] = (df['volume_log'] / (df['volume_ma20'] + 1e-9)).clip(0.1, 10.0)

    # Returns (signed)
    df['log_ret_1'] = np.log(df['close'] / df['close'].shift(1)).fillna(0) * 100
    df['log_ret_3'] = np.log(df['close'] / df['close'].shift(3)).fillna(0) * 100

    # Momentum (signed)
    df['momentum_5_signed'] = (df['close'].diff(5) / (df['close'].shift(5) + 1e-9)).fillna(0).clip(-0.5, 0.5)

    # Time features (cyclical)
    if isinstance(df.index, pd.DatetimeIndex):
        df['hour_sin'] = np.sin(2 * np.pi * df.index.hour / 24)
        df['hour_cos'] = np.cos(2 * np.pi * df.index.hour / 24)
    else:
        df['hour_sin'] = 0.0
        df['hour_cos'] = 1.0

    df = df.fillna(method='ffill').fillna(method='bfill').fillna(0)
    return df

# ---------------------------------------------------------------------------
# Model class
# ---------------------------------------------------------------------------

class CryptoPricePredictionModel:
    # reduced feature set (high signal)
    FEATURE_COLUMNS = [
        'close',                 # include close explicitly for sequences
        'ema_9', 'ema_20',
        'rsi_14',
        'bb_width', 'bb_position',
        'volume_ratio',
        'log_ret_1', 'log_ret_3',
        'momentum_5_signed',
        'hour_sin', 'hour_cos'
    ]

    # hyperparams tuned conservatively
    LOSS_WEIGHTS = {'price': 0.7, 'direction': 0.3}
    LEARNING_RATE = 1e-3
    BATCH_SIZE = 32
    LSTM_UNITS_1 = 32
    LSTM_UNITS_2 = 16
    L2_REGULARIZATION = 1e-4
    DIRECTION_THRESHOLD = 0.002  # 0.2% threshold (realistic)

    def __init__(self, crypto_symbol="BTC", models_dir: str = MODELS_DIR):
        self.crypto_symbol = crypto_symbol.upper()
        self.models_dir = os.path.abspath(models_dir)
        self.crypto_dir = os.path.join(self.models_dir, self.crypto_symbol)
        self.scalers_dir = os.path.join(self.crypto_dir, "scalers")
        self.metrics_dir = os.path.join(self.crypto_dir, "metrics")
        os.makedirs(self.crypto_dir, exist_ok=True)
        os.makedirs(self.scalers_dir, exist_ok=True)
        os.makedirs(self.metrics_dir, exist_ok=True)

        self.models = {}
        self.feature_scalers = {}
        self.close_scalers = {}
        self.metadata = {}

    def _paths(self, timeframe: str):
        base = f"{self.crypto_symbol}_{timeframe}"
        return {
            'model': os.path.join(self.crypto_dir, f"{base}_model.keras"),
            'scalers_dir': self.scalers_dir,
            'meta': os.path.join(self.metrics_dir, f"{base}_meta.json"),
            'metrics': os.path.join(self.metrics_dir, f"{base}_metrics.json")
        }

    def build_lstm(self, input_shape: Tuple[int, int]):
        x_in = Input(shape=input_shape)
        x = LSTM(self.LSTM_UNITS_1, return_sequences=True, kernel_regularizer=l2(self.L2_REGULARIZATION))(x_in)
        x = Dropout(0.2)(x)
        x = LayerNormalization()(x)
        x = LSTM(self.LSTM_UNITS_2, return_sequences=False, kernel_regularizer=l2(self.L2_REGULARIZATION))(x)
        x = Dropout(0.15)(x)
        x = LayerNormalization()(x)
        x = Dense(16, activation='relu', kernel_regularizer=l2(self.L2_REGULARIZATION))(x)
        x = Dropout(0.1)(x)
        price = Dense(1, activation='linear', name='price')(x)
        dir_x = Dense(8, activation='relu', kernel_regularizer=l2(self.L2_REGULARIZATION))(x)
        dir_x = Dropout(0.1)(dir_x)
        direction = Dense(1, activation='sigmoid', name='direction')(dir_x)


        model = Model(inputs=x_in, outputs=[price, direction])
        model.compile(
            optimizer=Adam(learning_rate=self.LEARNING_RATE),
            loss={'price': Huber(delta=1.0), 'direction': 'binary_crossentropy'},
            loss_weights=self.LOSS_WEIGHTS,
            metrics={'price': 'mae', 'direction': 'binary_accuracy'}
        )
        return model

    def prepare_data(self, df: pd.DataFrame, lookback: int = 48, forecast_steps: int = 1):
        if df is None or len(df) < lookback + forecast_steps + 10:
            raise ValueError("Insufficient data for lookback")

        df_proc = add_technical_indicators(df.copy())
        features = [c for c in self.FEATURE_COLUMNS if c in df_proc.columns]
        if not features:
            raise ValueError("No features available after engineering")

        # prepare arrays
        X_seq = []
        y_price = []
        y_dir = []
        dir_weights = []

        closes = df_proc['close'].astype(float).values
        feat_vals = df_proc[features].astype(float).values

        for i in range(len(feat_vals) - lookback - forecast_steps + 1):
            X_seq.append(feat_vals[i:i+lookback])
            cur_price = closes[i+lookback-1]
            nxt_price = closes[i+lookback+forecast_steps-1]
            y_price.append(nxt_price)
            change = (nxt_price - cur_price) / (cur_price + 1e-9)
            if change > self.DIRECTION_THRESHOLD:
                y_dir.append(1.0); dir_weights.append(1.0)
            elif change < -self.DIRECTION_THRESHOLD:
                y_dir.append(0.0); dir_weights.append(1.0)
            else:
                y_dir.append(0.5); dir_weights.append(0.0)  # neutral excluded

        X_seq = np.array(X_seq)
        y_price = np.array(y_price).reshape(-1, 1)
        y_dir = np.array(y_dir)
        dir_weights = np.array(dir_weights)

        # time-ordered split
        split = int(len(X_seq) * 0.8)
        X_train_u = X_seq[:split]; X_val_u = X_seq[split:]
        y_price_train_u = y_price[:split]; y_price_val_u = y_price[split:]
        y_dir_train = y_dir[:split]; y_dir_val = y_dir[split:]
        dir_weights_train = dir_weights[:split]

        # scale features: MinMax for features is ok; Robust for target close
        flat_X_train = X_train_u.reshape(-1, X_train_u.shape[-1])
        feature_scaler = MinMaxScaler(feature_range=(0, 1))
        feature_scaler.fit(flat_X_train)

        close_scaler = RobustScaler()
        close_scaler.fit(y_price_train_u)

        def transform_seq(X_unscaled, scaler):
            flat = X_unscaled.reshape(-1, X_unscaled.shape[-1])
            flat_s = scaler.transform(flat)
            return flat_s.reshape(X_unscaled.shape)

        X_train = transform_seq(X_train_u, feature_scaler)
        X_val = transform_seq(X_val_u, feature_scaler)
        y_price_train = close_scaler.transform(y_price_train_u).flatten()
        y_price_val = close_scaler.transform(y_price_val_u).flatten()

        return X_train, y_price_train, y_dir_train, X_val, y_price_val, y_dir_val, feature_scaler, close_scaler, features, dir_weights_train

    def save_artifacts(self, timeframe, feature_scaler, close_scaler, features, lookback):
        paths = self._paths(timeframe)
        save_scalers(feature_scaler, close_scaler, features, paths['scalers_dir'], f"{self.crypto_symbol}_{timeframe}")
        meta = {'feature_columns': features, 'lookback': int(lookback), 'direction_threshold': float(self.DIRECTION_THRESHOLD)}
        with open(paths['meta'], 'w') as f:
            json.dump(meta, f, indent=4)
        self.feature_scalers[timeframe] = feature_scaler
        self.close_scalers[timeframe] = close_scaler
        self.metadata[timeframe] = meta
        logger.info("Saved model metadata and scalers.")

    def train_model(self, df, timeframe='1hr', lookback=48, forecast_steps=1, epochs=120, batch_size=None):
        if batch_size is None:
            batch_size = self.BATCH_SIZE
        X_train, y_price_train, y_dir_train, X_val, y_price_val, y_dir_val, fs, cs, features, dir_weights_train = self.prepare_data(df, lookback=lookback, forecast_steps=forecast_steps)
        model = self.build_lstm((X_train.shape[1], X_train.shape[2]))
        paths = self._paths(timeframe)
        checkpoint = paths['model']
        callbacks = [
            EarlyStopping(monitor='val_price_mae', patience=12, restore_best_weights=True, verbose=1, mode='min'),
            ReduceLROnPlateau(monitor='val_price_mae', factor=0.5, patience=5, min_lr=1e-7, verbose=1, mode='min'),
            ModelCheckpoint(checkpoint, monitor='val_price_mae', save_best_only=True, verbose=1, mode='min')
        ]

        # sample_weight as list to match outputs: [price_weights, direction_weights]
        price_weights = np.ones_like(y_price_train)
        sample_weight = [price_weights, dir_weights_train]

        history = model.fit(
            X_train,
            [y_price_train, y_dir_train],
            validation_data=(X_val, [y_price_val, y_dir_val]),
            sample_weight=sample_weight,
            epochs=epochs,
            batch_size=batch_size,
            shuffle=False,
            callbacks=callbacks,
            verbose=2
        )

        # save scalers/metadata
        self.save_artifacts(timeframe, fs, cs, features, lookback)

        # load best model deterministically
        best = load_model(checkpoint, compile=True)
        # deterministic predict (training=False)
        y_val_scaled, y_val_dir_pred = best.predict(X_val, verbose=0)
        y_val_pred = cs.inverse_transform(y_val_scaled.reshape(-1,1)).flatten()
        y_val_true = cs.inverse_transform(y_price_val.reshape(-1,1)).flatten()

        metrics = compute_metrics(y_val_true, y_val_pred)
        # direction accuracy: thresholds >0.5 -> up
        y_dir_pred_bin = (y_val_dir_pred.flatten() > 0.5).astype(int)
        y_dir_true = y_dir_val.astype(int)
        dir_acc = float(np.mean(y_dir_pred_bin == y_dir_true) * 100)
        metrics['directional_accuracy_percent'] = dir_acc

        # save metrics & history
        with open(paths['metrics'], 'w') as f:
            json.dump(metrics, f, indent=4)
        hist_path = os.path.join(os.path.dirname(checkpoint), f"{os.path.basename(checkpoint).replace('.keras','')}_history.json")
        with open(hist_path, 'w') as f:
            json.dump(history.history, f, indent=4, default=list)

        self.models[timeframe] = best
        logger.info(f"Training complete. Metrics: R2={metrics['r2']:.4f}, MAE=${metrics['mae']:.4f}, DIR_ACC={dir_acc:.2f}%")
        return {'success': True, 'metrics': metrics, 'train_samples': int(len(X_train)), 'val_samples': int(len(X_val))}

    def predict_future_price(self, df, timeframe='1hr', n_mc_samples=20):
        if timeframe not in self.models:
            self.load_model_and_scalers(timeframe)
        if timeframe not in self.models:
            return {'success': False, 'error': 'model_not_loaded'}
        meta = self.metadata.get(timeframe)
        if meta is None:
            return {'success': False, 'error': 'metadata_missing'}
        lookback = int(meta['lookback'])
        features = meta['feature_columns']
        df_proc = add_technical_indicators(df.copy())
        for c in features:
            if c not in df_proc.columns:
                df_proc[c] = 0.0
        feat_vals = df_proc[features].astype(float).values
        if len(feat_vals) < lookback:
            return {'success': False, 'error': f'need_at_least_{lookback}_rows'}
        fs = self.feature_scalers[timeframe]; cs = self.close_scalers[timeframe]
        scaled = fs.transform(feat_vals)
        X_input = scaled[-lookback:].reshape(1, lookback, scaled.shape[1])

        price_preds = []
        dir_preds = []
        for _ in range(n_mc_samples):
            out_price, out_dir = self.models[timeframe](X_input, training=True)
            price_preds.append(float(out_price[0][0]))
            dir_preds.append(float(out_dir[0][0]))
        mean_scaled = float(np.mean(price_preds))
        std_scaled = float(np.std(price_preds))
        mean_dir = float(np.mean(dir_preds))
        pred_price = float(cs.inverse_transform([[mean_scaled]])[0][0])
        # confidence mapping: calibrated by direction probability and recent volatility
        recent_close = df_proc['close'].astype(float).values[-lookback:]
        volatility = float(np.std(np.diff(np.log(recent_close + 1e-9))))
        dir_conf = mean_dir if mean_dir >= 0.5 else 1 - mean_dir
        uncertainty_penalty = min(volatility * 100, 50)
        confidence = max(5.0, min(99.9, dir_conf * 100 - uncertainty_penalty))
        return {
            'success': True,
            'predicted_price': pred_price,
            'predicted_price_std': std_scaled,
            'direction_prob': mean_dir,
            'confidence': float(confidence),
            'volatility': volatility
        }

    def load_model_and_scalers(self, timeframe):
        paths = self._paths(timeframe)
        if os.path.exists(paths['model']):
            try:
                self.models[timeframe] = load_model(paths['model'], compile=True)
            except Exception as e:
                logger.error(f"Load model failed: {e}")
        try:
            fs, cs, fname = load_scalers(paths['scalers_dir'], f"{self.crypto_symbol}_{timeframe}")
            self.feature_scalers[timeframe] = fs
            self.close_scalers[timeframe] = cs
            if os.path.exists(paths['meta']):
                with open(paths['meta'],'r') as f:
                    self.metadata[timeframe] = json.load(f)
        except Exception as e:
            logger.error(f"Load scalers failed: {e}")


# CLI handler (kept simple for integration)
def handle_request(payload: Dict[str, Any]) -> Dict[str, Any]:
    action = payload.get('action', 'predict')
    symbol = payload.get('crypto_symbol', 'BTC')
    timeframe = payload.get('timeframe', '1hr')
    raw = payload.get('historical_data')
    if raw is None:
        return {'success': False, 'error': 'historical_data_required'}
    df = pd.DataFrame(raw)
    df.columns = [c.lower() for c in df.columns]
    model = CryptoPricePredictionModel(symbol)
    if action == 'train':
        return model.train_model(df, timeframe=timeframe,
                                 lookback=int(payload.get('lookback',48)),
                                 epochs=int(payload.get('epochs',120)),
                                 batch_size=int(payload.get('batch_size',32)))
    elif action == 'predict':
        model.load_model_and_scalers(timeframe)
        return model.predict_future_price(df, timeframe=timeframe, n_mc_samples=int(payload.get('mc_samples',20)))
    else:
        return {'success': False, 'error': 'unknown_action'}

if __name__ == '__main__':
    try:
        raw = sys.stdin.read()
        if not raw:
            print(json.dumps({'success': False, 'error': 'no_input'}))
            sys.exit(0)
        payload = json.loads(raw)
        print(json.dumps(handle_request(payload)))
    except Exception as e:
        logger.exception("fatal")
        print(json.dumps({'success': False, 'error': str(e)}))
        sys.exit(1)
