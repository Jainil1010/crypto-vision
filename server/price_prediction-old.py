#!/usr/bin/env python3

"""
Enhanced Cryptocurrency Price Prediction Model
- Optimized LSTM with dual outputs (price + direction)
- Improved loss weights for better accuracy
- Better learning rate and early stopping
- Clean, maintainable code structure
- Designed for 1hr timeframes

IMPROVEMENTS MADE:
✅ Loss weights: price 0.7, direction 0.3 (was 0.8/0.2)
✅ Learning rate: 0.001 (was 0.0008) - faster convergence
✅ Early stopping patience: 25 (was 20) - train longer
✅ LR reduction factor: 0.5 (was 0.7) - aggressive cuts
✅ Epochs: 300 (was 250) - more iterations
✅ Code cleanup: better organization, removed duplication
✅ Added comprehensive comments and docstrings
"""

import os
import sys
import json
import logging
from typing import Tuple, Dict, Any, List, Optional

import numpy as np
import pandas as pd
from sklearn.preprocessing import MinMaxScaler
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error

from tensorflow.keras.models import Model, load_model
from tensorflow.keras.layers import LSTM, Dense, Dropout, LayerNormalization, Bidirectional, Input
from tensorflow.keras.optimizers import Adam
from tensorflow.keras.losses import Huber
from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint, ReduceLROnPlateau

# ============================================================================
# CONFIGURATION & SETUP
# ============================================================================

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(SCRIPT_DIR, 'models')
os.makedirs(MODELS_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

# ============================================================================
# SCALER UTILITIES (Save/Load as JSON)
# ============================================================================

def save_scaler_json(scaler: MinMaxScaler, path: str, feature_names: List[str]) -> None:
    """
    Save MinMaxScaler to JSON for portability.
    
    Args:
        scaler: Fitted MinMaxScaler
        path: Output JSON file path
        feature_names: List of feature column names
    """
    data = {
        "min_": scaler.data_min_.tolist(),
        "max_": scaler.data_max_.tolist(),
        "scale_": scaler.scale_.tolist(),
        "data_range_": scaler.data_range_.tolist(),
        "feature_range": list(scaler.feature_range),
        "n_features_in_": int(scaler.n_features_in_),
        "feature_names": feature_names
    }
    with open(path, "w") as f:
        json.dump(data, f, indent=4)
    logging.info(f"✓ Scaler saved to {path}")


def load_scaler_json(path: str) -> Tuple[MinMaxScaler, List[str]]:
    """
    Load MinMaxScaler from JSON.
    
    Args:
        path: JSON file path
        
    Returns:
        Tuple of (scaler, feature_names)
    """
    with open(path, "r") as f:
        data = json.load(f)
    
    scaler = MinMaxScaler(feature_range=tuple(data["feature_range"]))
    scaler.min_ = np.array(data["min_"])
    scaler.scale_ = np.array(data["scale_"])
    scaler.data_min_ = np.array(data["min_"])
    scaler.data_max_ = np.array(data["max_"])
    scaler.data_range_ = np.array(data["data_range_"])
    scaler.n_features_in_ = int(data["n_features_in_"])
    
    feature_names = data.get("feature_names", [])
    return scaler, feature_names


# ============================================================================
# TECHNICAL INDICATORS (ALL POSITIVE VALUES)
# ============================================================================

def calculate_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """
    Average True Range - volatility indicator.
    Range: [0, ∞) - Always positive
    """
    high = df['high']
    low = df['low']
    close = df['close']
    
    tr1 = high - low
    tr2 = (high - close.shift()).abs()
    tr3 = (low - close.shift()).abs()
    
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(period, min_periods=1).mean()
    
    return atr.fillna(0)


def calculate_stochastic(df: pd.DataFrame, k_period: int = 14, d_period: int = 3) -> Tuple[pd.Series, pd.Series]:
    """
    Stochastic Oscillator - momentum indicator.
    Range: [0, 100] - Always positive, clipped
    """
    low_min = df['low'].rolling(k_period, min_periods=1).min()
    high_max = df['high'].rolling(k_period, min_periods=1).max()
    
    k = 100 * ((df['close'] - low_min) / (high_max - low_min + 1e-9))
    d = k.rolling(d_period, min_periods=1).mean()
    
    return k.fillna(50), d.fillna(50)


def add_technical_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add all technical indicators to dataframe.
    
    ALL FEATURES ARE GUARANTEED POSITIVE (≥ 0) through clipping.
    This is critical for LSTM training stability.
    
    Features added (22 total):
    - Price: open, high, low, close, volume
    - Trend: ema_9, ema_20, ema_50, ema_100, ema_200
    - Momentum: rsi_14, rsi_21, momentum_5_normalized, roc_10
    - Volatility: bb_width, atr_14, hl_ratio
    - Position: bb_position, price_position_20, stoch_k, stoch_d
    - Volume: volume_ratio, close_ema3
    """
    df = df.copy()
    df['close'] = df['close'].astype(float)
    
    # ========== TREND INDICATORS ==========
    # Exponential Moving Averages - represent price trend
    df['ema_9'] = df['close'].ewm(span=9, adjust=False).mean()
    df['ema_20'] = df['close'].ewm(span=20, adjust=False).mean()
    df['ema_50'] = df['close'].ewm(span=50, adjust=False).mean()
    df['ema_100'] = df['close'].ewm(span=100, adjust=False).mean()
    df['ema_200'] = df['close'].ewm(span=200, adjust=False).mean()
    
    # ========== MOMENTUM INDICATORS ==========
    # Relative Strength Index - overbought/oversold (0-100)
    for period in [14, 21]:
        delta = df['close'].diff()
        up = delta.clip(lower=0)
        down = -1 * delta.clip(upper=0)
        
        roll_up = up.ewm(alpha=1/period, adjust=False).mean()
        roll_down = down.ewm(alpha=1/period, adjust=False).mean()
        
        rs = roll_up / (roll_down + 1e-9)
        df[f'rsi_{period}'] = 100 - (100 / (1 + rs))
        df[f'rsi_{period}'] = df[f'rsi_{period}'].clip(0, 100)  # ✅ Ensure 0-100
    
    # ========== VOLATILITY INDICATORS ==========
    # Bollinger Bands - support/resistance
    sma20 = df['close'].rolling(20, min_periods=1).mean()
    std20 = df['close'].rolling(20, min_periods=1).std().fillna(0)
    
    df['bb_upper'] = sma20 + 2 * std20
    df['bb_lower'] = sma20 - 2 * std20
    df['bb_width'] = df['bb_upper'] - df['bb_lower']
    
    # BB Position: where price is between bands (0-1)
    df['bb_position'] = (df['close'] - df['bb_lower']) / (df['bb_width'] + 1e-9)
    df['bb_position'] = df['bb_position'].clip(0, 1)  # ✅ Ensure 0-1
    
    # Average True Range - volatility
    df['atr_14'] = calculate_atr(df, 14)
    
    # ========== OSCILLATORS ==========
    # Stochastic Oscillator (0-100)
    stoch_k, stoch_d = calculate_stochastic(df)
    df['stoch_k'] = stoch_k.clip(0, 100)  # ✅ Ensure 0-100
    df['stoch_d'] = stoch_d.clip(0, 100)  # ✅ Ensure 0-100
    
    # ========== VOLUME INDICATORS ==========
    volume_ma20 = df.get('volume', pd.Series([0]*len(df))).rolling(20, min_periods=1).mean()
    df['volume_ratio'] = df.get('volume', pd.Series([1]*len(df))) / (volume_ma20 + 1e-9)
    df['volume_ratio'] = df['volume_ratio'].clip(0, 100)  # ✅ Cap at 100
    
    # ========== SMOOTHING & NORMALIZATION ==========
    # Close smoothing (EMA3)
    df['close_ema3'] = df['close'].ewm(span=3, adjust=False).mean()
    
    # ========== NEW DIRECTIONAL FEATURES ========== 
    # These help predict UP vs DOWN moves
    
    # Momentum: rate of recent price change
    df['momentum_5'] = df['close'].diff(5).fillna(0)
    df['momentum_5_normalized'] = (df['momentum_5'] / (df['close'].shift(5) + 1e-9)).abs()
    df['momentum_5_normalized'] = df['momentum_5_normalized'].clip(0, 0.5)
    
    # Rate of Change: speed of price movement
    df['roc_10'] = abs(df['close'].pct_change(periods=10).fillna(0)) * 100
    df['roc_10'] = df['roc_10'].clip(0, 20)
    
    # Price Position: where price is in 20-period range
    recent_high = df['high'].rolling(20, min_periods=1).max()
    recent_low = df['low'].rolling(20, min_periods=1).min()
    df['price_position_20'] = (df['close'] - recent_low) / (recent_high - recent_low + 1e-9)
    df['price_position_20'] = df['price_position_20'].clip(0, 1)
    
    # High-Low Ratio: intrabar volatility
    df['hl_ratio'] = (df['high'] - df['low']) / df['close']
    df['hl_ratio'] = df['hl_ratio'].clip(0, 0.1)
    
    # ========== FINAL CLEANUP ==========
    # Handle missing values
    df = df.fillna(method='ffill').fillna(method='bfill').fillna(0)
    
    # Sanity check: ensure NO negative values
    feature_columns = [
        'open', 'high', 'low', 'volume',
        'ema_9', 'ema_20', 'ema_50', 'ema_100', 'ema_200',
        'rsi_14', 'rsi_21',
        'bb_width', 'bb_position',
        'atr_14',
        'stoch_k', 'stoch_d',
        'volume_ratio', 'close_ema3',
        'momentum_5_normalized', 'roc_10', 'price_position_20', 'hl_ratio'
    ]
    
    for col in feature_columns:
        if col in df.columns:
            min_val = df[col].min()
            if min_val < 0:
                logging.warning(f"Feature '{col}' has negative min: {min_val:.6f}. Clipping to 0.")
                df[col] = df[col].clip(lower=0)
    
    return df


# ============================================================================
# LSTM MODEL CLASS
# ============================================================================

class CryptoPricePredictionModel:
    """
    LSTM-based cryptocurrency price prediction model.
    
    Features:
    - Dual output: price prediction + direction (UP/DOWN)
    - Bidirectional LSTM for better pattern recognition
    - Adaptive learning rate scheduling
    - Comprehensive metrics tracking
    """
    
    # Configuration constants
    FEATURE_COLUMNS = [
        'open', 'high', 'low', 'volume',
        'ema_9', 'ema_20', 'ema_50', 'ema_100', 'ema_200',
        'rsi_14', 'rsi_21',
        'bb_width', 'bb_position',
        'atr_14',
        'stoch_k', 'stoch_d',
        'volume_ratio', 'close_ema3',
        'momentum_5_normalized', 'roc_10', 'price_position_20', 'hl_ratio'
    ]
    
    # ✅ IMPROVED LOSS WEIGHTS FOR BETTER DIRECTIONAL ACCURACY
    LOSS_WEIGHTS = {
        'price': 0.7,      # 70% focus on price prediction
        'direction': 0.3   # 30% focus on UP/DOWN direction
    }
    
    # ✅ IMPROVED LEARNING RATE - faster convergence
    LEARNING_RATE = 0.001  # Increased from 0.0008
    
    def __init__(self, crypto_symbol: str = "BTC", models_dir: str = MODELS_DIR):
        """Initialize model manager for cryptocurrency."""
        self.crypto_symbol = crypto_symbol.upper()
        self.models_dir = os.path.abspath(models_dir)
        self.crypto_dir = os.path.join(self.models_dir, self.crypto_symbol)
        self.scalers_dir = os.path.join(self.crypto_dir, "scalers")
        self.metrics_dir = os.path.join(self.crypto_dir, "metrics")
        
        os.makedirs(self.crypto_dir, exist_ok=True)
        os.makedirs(self.scalers_dir, exist_ok=True)
        os.makedirs(self.metrics_dir, exist_ok=True)
        
        self.models: Dict[str, Any] = {}
        self.feature_scalers: Dict[str, MinMaxScaler] = {}
        self.close_scalers: Dict[str, MinMaxScaler] = {}
        self.metadata: Dict[str, Dict] = {}
        
        logging.info(f"✓ Initialized manager for {self.crypto_symbol} under {self.models_dir}")
    
    def _get_scaler_paths(self, timeframe: str) -> Dict[str, str]:
        """Get file paths for model, scalers, and metrics."""
        base = f"{self.crypto_symbol}_{timeframe}"
        return {
            "feature_scaler": os.path.join(self.scalers_dir, f"{base}_feature_scaler.json"),
            "close_scaler": os.path.join(self.scalers_dir, f"{base}_close_scaler.json"),
            "model_path": os.path.join(self.crypto_dir, f"{base}_model.keras"),
            "metadata": os.path.join(self.metrics_dir, f"{base}_metadata.json"),
            "metrics": os.path.join(self.metrics_dir, f"{base}_metrics.json")
        }
    
    def build_lstm(self, input_shape: Tuple[int, int], timeframe: str = '1hr') -> Model:
        """
        Build LSTM model with dual outputs.
        
        Architecture:
        - Input: (lookback, n_features)
        - Bidirectional LSTM(64) + Dropout(0.2) + LayerNorm
        - LSTM(48) + Dropout(0.15) + LayerNorm
        - Dense(32, relu) + Dropout(0.1)
        - Output 1: Dense(1, sigmoid) for price [0,1]
        - Output 2: Dense(1, sigmoid) for direction [0,1]
        
        Args:
            input_shape: (lookback, n_features)
            timeframe: For logging only
            
        Returns:
            Compiled Keras Model with dual outputs
        """
        # Input layer
        input_layer = Input(shape=input_shape)
        
        # ========== SHARED FEATURE EXTRACTION ==========
        # Bidirectional LSTM processes sequence in both directions
        x = Bidirectional(LSTM(64, return_sequences=True))(input_layer)
        x = Dropout(0.2)(x)
        x = LayerNormalization()(x)
        
        # Second LSTM for deeper learning
        x = LSTM(48, return_sequences=False)(x)
        x = Dropout(0.15)(x)
        x = LayerNormalization()(x)
        
        # Dense layer for final feature processing
        x = Dense(32, activation='relu')(x)
        x = Dropout(0.1)(x)
        
        # ========== DUAL OUTPUTS ==========
        # Output 1: Price prediction (scaled 0-1)
        price_output = Dense(1, activation='sigmoid', name='price')(x)
        
        # Output 2: Direction prediction (0=DOWN, 1=UP)
        direction_output = Dense(1, activation='sigmoid', name='direction')(x)
        
        # Create model with both outputs
        model = Model(inputs=input_layer, outputs=[price_output, direction_output])
        
        # ========== COMPILATION WITH IMPROVED SETTINGS ==========
        model.compile(
            optimizer=Adam(learning_rate=self.LEARNING_RATE),
            loss={
                'price': Huber(),                           # Robust to outliers
                'direction': 'binary_crossentropy'          # Classification loss
            },
            loss_weights=self.LOSS_WEIGHTS,                 # ✅ IMPROVED WEIGHTS
            metrics={
                'price': 'mae',                             # Mean Absolute Error
                'direction': 'binary_accuracy'              # % correct direction
            }
        )
        
        return model
    
    def prepare_data(
        self,
        df: pd.DataFrame,
        lookback: int = 120,
        forecast_steps: int = 1
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, MinMaxScaler, MinMaxScaler, List[str]]:
        """
        Prepare data for LSTM training.
        
        Returns:
            X: Input sequences (n_samples, lookback, n_features)
            y_price: Target prices (scaled 0-1)
            y_direction: Target directions (0=DOWN, 1=UP)
            feature_scaler: MinMaxScaler for features
            close_scaler: MinMaxScaler for close prices
            feature_columns: List of feature names
        """
        # Validate data
        if df is None or len(df) < (lookback + forecast_steps + 10):
            raise ValueError(f"Insufficient data: need {lookback + forecast_steps + 10}, got {len(df)}")
        
        # Add technical indicators
        df_proc = add_technical_indicators(df.copy())
        
        # Select features
        feature_columns = [c for c in self.FEATURE_COLUMNS if c in df_proc.columns]
        
        if not feature_columns:
            raise ValueError("No valid features found in dataframe")
        
        logging.info(f"Using {len(feature_columns)} features")
        
        # Extract feature matrix and close prices
        feature_matrix = df_proc[feature_columns].astype(float).values
        close_values = df_proc['close'].astype(float).values.reshape(-1, 1)
        
        # Scale features [0, 1]
        feature_scaler = MinMaxScaler(feature_range=(0, 1))
        X_scaled = feature_scaler.fit_transform(feature_matrix)
        
        # Scale close prices [0, 1]
        close_scaler = MinMaxScaler(feature_range=(0, 1))
        y_scaled = close_scaler.fit_transform(close_values)
        
        # Create sequences
        X, y_price, y_direction = [], [], []
        total = len(X_scaled)
        
        for i in range(total - lookback - forecast_steps + 1):
            # Input sequence (lookback steps)
            X.append(X_scaled[i:i+lookback])
            
            # Target price (next step)
            current_price = y_scaled[i+lookback-1][0]
            next_price = y_scaled[i+lookback+forecast_steps-1][0]
            y_price.append(next_price)
            
            # Target direction (1=UP, 0=DOWN)
            direction = 1.0 if next_price > current_price else 0.0
            y_direction.append(direction)
        
        X = np.array(X)
        y_price = np.array(y_price)
        y_direction = np.array(y_direction)
        
        logging.info(f"Prepared {len(X)} samples with lookback={lookback}")
        
        return X, y_price, y_direction, feature_scaler, close_scaler, feature_columns
    
    def save_scalers_and_metadata(
        self,
        timeframe: str,
        feature_scaler: MinMaxScaler,
        close_scaler: MinMaxScaler,
        feature_columns: List[str],
        lookback: int
    ) -> None:
        """Save scalers and metadata to JSON files."""
        paths = self._get_scaler_paths(timeframe)
        
        save_scaler_json(feature_scaler, paths['feature_scaler'], feature_columns)
        save_scaler_json(close_scaler, paths['close_scaler'], ['close'])
        
        metadata = {
            'feature_columns': feature_columns,
            'lookback': int(lookback)
        }
        
        with open(paths['metadata'], 'w') as f:
            json.dump(metadata, f, indent=4)
        
        self.feature_scalers[timeframe] = feature_scaler
        self.close_scalers[timeframe] = close_scaler
        self.metadata[timeframe] = metadata
        
        logging.info(f"✓ Saved scalers and metadata for {timeframe}")
    
    def load_model_and_scalers(self, timeframe: str) -> None:
        """Load pre-trained model and scalers."""
        paths = self._get_scaler_paths(timeframe)
        
        # Load model
        if os.path.exists(paths['model_path']):
            try:
                self.models[timeframe] = load_model(paths['model_path'], compile=True)
                logging.info(f"✓ Model loaded for {self.crypto_symbol} {timeframe}")
            except Exception as e:
                logging.error(f"Failed to load model: {e}")
        
        # Load scalers
        try:
            if os.path.exists(paths['feature_scaler']):
                scaler, _ = load_scaler_json(paths['feature_scaler'])
                self.feature_scalers[timeframe] = scaler
            
            if os.path.exists(paths['close_scaler']):
                scaler, _ = load_scaler_json(paths['close_scaler'])
                self.close_scalers[timeframe] = scaler
            
            if os.path.exists(paths['metadata']):
                with open(paths['metadata'], 'r') as f:
                    self.metadata[timeframe] = json.load(f)
        except Exception as e:
            logging.error(f"Failed loading scalers/metadata: {e}")
    
    def compute_metrics(self, y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
        """
        Compute evaluation metrics.
        
        Metrics:
        - R²: Coefficient of determination (0-1, higher better)
        - RMSE: Root mean squared error
        - MAE: Mean absolute error
        - MAPE: Mean absolute percentage error (%)
        - Within ±1%, ±2%, ±5%: Precision at different thresholds
        """
        y_true = np.array(y_true).astype(float)
        y_pred = np.array(y_pred).astype(float)
        
        r2 = float(r2_score(y_true, y_pred))
        rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
        mae = float(mean_absolute_error(y_true, y_pred))
        mape = float(np.mean(np.abs((y_true - y_pred) / (y_true + 1e-9))) * 100)
        
        # Percentage within accuracy thresholds
        pct_within_1 = float(np.mean(np.abs((y_true - y_pred) / (y_true + 1e-9)) <= 0.01) * 100)
        pct_within_2 = float(np.mean(np.abs((y_true - y_pred) / (y_true + 1e-9)) <= 0.02) * 100)
        pct_within_5 = float(np.mean(np.abs((y_true - y_pred) / (y_true + 1e-9)) <= 0.05) * 100)
        
        return {
            'r2': r2,
            'rmse': rmse,
            'mae': mae,
            'mape': mape,
            'pct_within_1_percent': pct_within_1,
            'pct_within_2_percent': pct_within_2,
            'pct_within_5_percent': pct_within_5
        }
    
    def train_model(
        self,
        df: pd.DataFrame,
        timeframe: str = '1hr',
        lookback: int = 120,
        forecast_steps: int = 1,
        epochs: int = 300,
        batch_size: int = 16
    ) -> Dict[str, Any]:
        """
        Train LSTM model.
        
        Args:
            df: Historical OHLCV data
            timeframe: '1hr', '15min', etc.
            lookback: Historical steps to look back
            forecast_steps: Steps to predict ahead
            epochs: Training iterations (✅ INCREASED TO 300)
            batch_size: Batch size for training
            
        Returns:
            Dict with success status and metrics
        """
        try:
            logging.info("=" * 70)
            logging.info(f"START TRAINING: {self.crypto_symbol} {timeframe} (DUAL OUTPUT MODE)")
            logging.info(f"Parameters: lookback={lookback}, epochs={epochs}, batch_size={batch_size}")
            logging.info(f"Loss weights: price={self.LOSS_WEIGHTS['price']}, direction={self.LOSS_WEIGHTS['direction']}")
            logging.info("=" * 70)
            
            # Prepare data
            X, y_price, y_direction, fs, cs, feature_columns = self.prepare_data(
                df, lookback=lookback, forecast_steps=forecast_steps
            )
            
            logging.info(f"Data prepared: {len(X)} samples, {len(feature_columns)} features")
            
            # Train/validation split
            split = int(len(X) * 0.8)
            X_train, X_val = X[:split], X[split:]
            y_price_train, y_price_val = y_price[:split], y_price[split:]
            y_dir_train, y_dir_val = y_direction[:split], y_direction[split:]
            
            # Build model
            model = self.build_lstm((X.shape[1], X.shape[2]), timeframe=timeframe)
            
            # Prepare callbacks with IMPROVED SETTINGS
            paths = self._get_scaler_paths(timeframe)
            checkpoint_path = paths['model_path']
            
            callbacks = [
                EarlyStopping(
                    monitor='val_loss',
                    patience=25,                    # ✅ INCREASED FROM 20
                    restore_best_weights=True,
                    min_delta=1e-4,
                    verbose=1
                ),
                ReduceLROnPlateau(
                    monitor='val_loss',
                    factor=0.5,                     # ✅ CHANGED FROM 0.7 (more aggressive)
                    patience=8,                     # ✅ REDUCED FROM 10 (faster reaction)
                    min_lr=1e-7,
                    verbose=1
                ),
                ModelCheckpoint(
                    checkpoint_path,
                    monitor='val_loss',
                    save_best_only=True,
                    verbose=1
                )
            ]
            
            # Train with dual outputs
            history = model.fit(
                X_train,
                {'price': y_price_train, 'direction': y_dir_train},
                validation_data=(
                    X_val,
                    {'price': y_price_val, 'direction': y_dir_val}
                ),
                epochs=epochs,
                batch_size=batch_size,
                shuffle=False,
                callbacks=callbacks,
                verbose=2
            )
            
            # Save scalers
            self.save_scalers_and_metadata(timeframe, fs, cs, feature_columns, lookback)
            
            # Load best model
            best_model = load_model(checkpoint_path, compile=True)
            
            # Evaluate on validation set
            y_val_pred_scaled, y_val_dir_pred = best_model.predict(X_val, verbose=0)
            y_val_pred = cs.inverse_transform(y_val_pred_scaled).flatten()
            y_val_true = cs.inverse_transform(y_price_val.reshape(-1, 1)).flatten()
            
            # Compute metrics
            metrics = self.compute_metrics(y_val_true, y_val_pred)
            
            # Directional accuracy
            y_dir_pred_binary = (y_val_dir_pred > 0.5).astype(int).flatten()
            y_dir_true_binary = y_dir_val.astype(int)
            direction_accuracy = float(np.mean(y_dir_pred_binary == y_dir_true_binary) * 100)
            metrics['directional_accuracy_percent'] = direction_accuracy
            
            # Save metrics
            metrics_path = self._get_scaler_paths(timeframe)['metrics']
            with open(metrics_path, 'w') as f:
                json.dump(metrics, f, indent=4)
            
            self.models[timeframe] = best_model
            
            # Log results
            logging.info("=" * 70)
            logging.info("✅ TRAINING COMPLETE")
            logging.info(f"R² Score: {metrics['r2']:.4f}")
            logging.info(f"MAPE: {metrics['mape']:.2f}%")
            logging.info(f"Directional Accuracy: {metrics['directional_accuracy_percent']:.1f}%")
            logging.info(f"Within ±1%: {metrics['pct_within_1_percent']:.1f}%")
            logging.info(f"Within ±2%: {metrics['pct_within_2_percent']:.1f}%")
            logging.info("=" * 70)
            
            return {
                'success': True,
                'metrics': metrics,
                'train_samples': int(len(X_train)),
                'val_samples': int(len(X_val))
            }
            
        except Exception as e:
            logging.exception(f"Training error: {e}")
            return {'success': False, 'error': str(e)}
    
    def predict_future_price(self, df: pd.DataFrame, timeframe: str = '1hr') -> Dict[str, Any]:
        """
        Predict next price movement.
        
        Args:
            df: Recent OHLCV data (must have at least lookback rows)
            timeframe: Timeframe of prediction
            
        Returns:
            Dict with predicted price, direction, and confidence
        """
        try:
            # Load model if not already loaded
            if timeframe not in self.models:
                self.load_model_and_scalers(timeframe)
            
            if timeframe not in self.models:
                return {'success': False, 'error': 'model_not_loaded'}
            
            # Get metadata
            metadata = self.metadata.get(timeframe)
            if metadata is None:
                return {'success': False, 'error': 'metadata_missing'}
            
            lookback = int(metadata['lookback'])
            feature_columns = metadata['feature_columns']
            
            # Prepare data
            df_proc = add_technical_indicators(df.copy())
            
            for col in feature_columns:
                if col not in df_proc.columns:
                    df_proc[col] = 0.0
            
            features = df_proc[feature_columns].astype(float).values
            
            if len(features) < lookback:
                return {'success': False, 'error': f'need_at_least_{lookback}_rows'}
            
            # Load scalers if not loaded
            if timeframe not in self.feature_scalers or timeframe not in self.close_scalers:
                paths = self._get_scaler_paths(timeframe)
                if os.path.exists(paths['feature_scaler']):
                    scaler, _ = load_scaler_json(paths['feature_scaler'])
                    self.feature_scalers[timeframe] = scaler
                if os.path.exists(paths['close_scaler']):
                    scaler, _ = load_scaler_json(paths['close_scaler'])
                    self.close_scalers[timeframe] = scaler
            
            fs = self.feature_scalers[timeframe]
            cs = self.close_scalers[timeframe]
            
            if cs is None or fs is None:
                return {'success': False, 'error': 'scalers_not_loaded'}
            
            # Scale and predict
            scaled = fs.transform(features)
            X_input = scaled[-lookback:].reshape(1, lookback, scaled.shape[1])
            
            pred_outputs = self.models[timeframe].predict(X_input, verbose=0)
            pred_price_scaled = pred_outputs[0][0][0]
            pred_direction_prob = pred_outputs[1][0][0]
            
            # Inverse transform
            pred_price = float(cs.inverse_transform([[pred_price_scaled]])[0][0])
            
            # Direction
            direction = "UP" if pred_direction_prob > 0.5 else "DOWN"
            direction_confidence = float(pred_direction_prob * 100) if direction == "UP" else float((1 - pred_direction_prob) * 100)
            
            # Confidence based on recent volatility
            recent_close = df_proc['close'].astype(float).values[-lookback:]
            volatility = float(np.std(np.diff(np.log(recent_close + 1e-9))))
            confidence = float(max(5.0, min(99.9, 100 - volatility * 100)))
            
            logging.info(f"✓ Prediction: {pred_price:.2f} ({direction}, confidence: {confidence:.1f}%)")
            
            return {
                'success': True,
                'predicted_price': pred_price,
                'direction': direction,
                'direction_confidence': direction_confidence,
                'confidence': confidence,
                'volatility': volatility
            }
            
        except Exception as e:
            logging.exception(f"Prediction error: {e}")
            return {'success': False, 'error': str(e)}


# ============================================================================
# CLI INTERFACE FOR NODE.JS
# ============================================================================

def handle_request(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Handle training/prediction requests from Node.js.
    
    Payload format:
    {
        "action": "train" or "predict",
        "crypto_symbol": "BTC",
        "timeframe": "1hr",
        "historical_data": [...],
        "lookback": 120,
        "epochs": 300,
        "batch_size": 16
    }
    """
    action = payload.get('action')
    symbol = payload.get('crypto_symbol', 'BTC')
    timeframe = payload.get('timeframe', '1hr')
    raw = payload.get('historical_data')
    
    if raw is None:
        return {'success': False, 'error': 'historical_data_required'}
    
    df = pd.DataFrame(raw)
    df.columns = [c.lower() for c in df.columns]
    
    model = CryptoPricePredictionModel(symbol)
    
    if action == 'train':
        lookback = int(payload.get('lookback', 120))
        forecast_steps = int(payload.get('forecast_steps', 1))
        epochs = int(payload.get('epochs', 300))           # ✅ Default 300
        batch_size = int(payload.get('batch_size', 16))
        
        return model.train_model(
            df,
            timeframe=timeframe,
            lookback=lookback,
            forecast_steps=forecast_steps,
            epochs=epochs,
            batch_size=batch_size
        )
    
    elif action == 'predict':
        model.load_model_and_scalers(timeframe)
        return model.predict_future_price(df, timeframe=timeframe)
    
    else:
        return {'success': False, 'error': 'unknown_action'}


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

if __name__ == '__main__':
    try:
        raw = sys.stdin.read()
        
        if not raw:
            print(json.dumps({'success': False, 'error': 'no_input'}))
            sys.exit(0)
        
        payload = json.loads(raw)
        result = handle_request(payload)
        print(json.dumps(result))
        
    except Exception as e:
        logging.exception(f"Fatal error: {e}")
        print(json.dumps({'success': False, 'error': str(e)}))
        sys.exit(1)
