#!/usr/bin/env python3
"""
Optimized 1hr Model Trainer - Train one crypto at a time
Focus: Only 1hr timeframe with CRYPTO-SPECIFIC parameters
Prevents negative predictions with validation
"""

import time
import requests
import pandas as pd
import numpy as np
import os
import json
import sys
from price_prediction import CryptoPricePredictionModel

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(SCRIPT_DIR, 'models')
os.makedirs(MODELS_DIR, exist_ok=True)

print(f"[INFO] Models will be saved to: {MODELS_DIR}")

# Binance interval mapping
BINANCE_MAP = {'1hr': '1h'}

# ✅ CRYPTO-SPECIFIC OPTIMIZED CONFIGS
TIMEFRAME_CONFIG = {
    'BTC': {
        'candles': 12000,      # Lower volatility needs less data
        'lookback': 60,        # VERY SHORT - 2.5 hours
        'epochs': 250,
        'batch_size': 16,
        'description': 'BTC: Ultra-high volatility'
    },
    'ETH': {
        'candles': 20000,
        'lookback': 100,       # MEDIUM SHORT - 4+ hours
        'epochs': 250,
        'batch_size': 16,
        'description': 'ETH: High volatility'
    },
    'BNB': {
        'candles': 20000,
        'lookback': 120,       # MEDIUM - 5 hours
        'epochs': 250,
        'batch_size': 16,
        'description': 'BNB: Medium volatility'
    },
    'ADA': {
        'candles': 20000,
        'lookback': 120,       # MEDIUM - 5 hours
        'epochs': 250,
        'batch_size': 16,
        'description': 'ADA: Medium volatility'
    },
    'XRP': {
        'candles': 20000,
        'lookback': 120,       # MEDIUM - 5 hours
        'epochs': 250,
        'batch_size': 16,
        'description': 'XRP: Lower volatility'
    }
}

def fetch_many_klines(symbol: str, interval: str, limit_per_call=1000, total_needed=20000):
    """Fetch historical klines from Binance with pagination"""
    bin_int = BINANCE_MAP.get(interval, interval)
    url = "https://api.binance.com/api/v3/klines"
    all_rows = []
    end_time = None
    remaining = total_needed
    attempts = 0
    
    print(f"  [→] Fetching {total_needed} candles for {symbol} at {interval}...")
    
    while remaining > 0 and attempts < 80:
        params = {
            'symbol': symbol.upper(),
            'interval': bin_int,
            'limit': min(limit_per_call, remaining)
        }
        if end_time:
            params['endTime'] = int(end_time)
        
        try:
            resp = requests.get(url, params=params, timeout=15)
            if resp.status_code != 200:
                print(f"  [!] HTTP error {resp.status_code}: {resp.text[:100]}")
                attempts += 1
                time.sleep(2 + attempts)
                continue
            
            data = resp.json()
            if not data:
                print("  [!] No more data available from API")
                break
            
            all_rows = data + all_rows
            earliest = data[0][0]
            end_time = earliest - 1
            remaining = total_needed - len(all_rows)
            attempts += 1
            
            if len(all_rows) % 2000 == 0:
                print(f"  [→] Progress: {len(all_rows)}/{total_needed} candles...")
            
            time.sleep(0.25)  # Rate limiting
            
        except Exception as e:
            print(f"  [!] Request error: {e}")
            attempts += 1
            time.sleep(3)
            continue
    
    if not all_rows:
        print("  [✗] Failed to fetch any data")
        return pd.DataFrame()
    
    df = pd.DataFrame(all_rows, columns=[
        "timestamp","open","high","low","close","volume","close_time",
        "qav","trades","tbb","tbq","ignore"
    ])
    df = df[["timestamp","open","high","low","close","volume"]]
    
    for c in ["open","high","low","close","volume"]:
        df[c] = df[c].astype(float)
    
    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
    df = df.reset_index(drop=True)
    
    print(f"  [✓] Successfully fetched {len(df)} candles")
    return df

def validate_training_data(df, crypto_symbol, timeframe):
    """Enhanced validation to prevent scaler corruption"""
    print(f"\n  [🔍 Validating Data] {crypto_symbol} {timeframe}")
    
    if df is None or df.empty:
        print(f"  [✗] DataFrame is empty!")
        return None
    
    # Check for required columns
    required_cols = ['open', 'high', 'low', 'close', 'volume']
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        print(f"  [✗] Missing columns: {missing_cols}")
        return None
    
    # Ensure numeric types
    for col in required_cols:
        if not np.issubdtype(df[col].dtype, np.number):
            try:
                df[col] = df[col].astype(float)
                print(f"  [→] Converted '{col}' to float")
            except:
                print(f"  [✗] Cannot convert '{col}' to numeric")
                return None
    
    # Handle NaN values
    nan_count = df.isnull().sum().sum()
    if nan_count > 0:
        print(f"  [⚠️] Found {nan_count} NaN values - filling...")
        df = df.fillna(method='ffill').fillna(method='bfill').fillna(0)
        
        remaining_nan = df.isnull().sum().sum()
        if remaining_nan > 0:
            print(f"  [✗] Still have {remaining_nan} NaN values!")
            return None
        print(f"  [✓] NaN values filled")
    
    # Check for infinite values
    inf_count = np.isinf(df[required_cols].values).sum()
    if inf_count > 0:
        print(f"  [✗] Found {inf_count} infinite values!")
        return None
    
    # Price validity
    close_prices = df['close'].values
    if len(close_prices) == 0:
        print(f"  [✗] No price data!")
        return None
    
    close_min = close_prices.min()
    close_max = close_prices.max()
    
    if close_min <= 0 or close_max <= 0:
        print(f"  [✗] Invalid prices: min=${close_min:.2f}, max=${close_max:.2f}")
        return None
    
    # Check price range
    price_range_ratio = close_max / close_min
    if price_range_ratio > 10:
        print(f"  [⚠️] Extreme price range: {price_range_ratio:.1f}x")
    
    # Minimum data requirement
    if len(df) < 500:
        print(f"  [✗] Insufficient data: {len(df)} rows (need 500+)")
        return None
    
    # Remove duplicates
    if df['timestamp'].duplicated().any():
        dup_count = df['timestamp'].duplicated().sum()
        print(f"  [⚠️] Removing {dup_count} duplicate timestamps...")
        df = df.drop_duplicates(subset=['timestamp'], keep='first')
    
    # Final validation stats
    print(f"  [✓] Validation Passed:")
    print(f"      Rows: {len(df):,}")
    print(f"      Price Range: ${close_min:.2f} - ${close_max:.2f}")
    print(f"      Spread: ${close_max - close_min:.2f} ({price_range_ratio:.2f}x)")
    print(f"      Avg Volume: {df['volume'].mean():.0f}")
    
    return df

def train_single_crypto_1hr(crypto_symbol):
    """
    Train a single crypto for 1hr timeframe with CRYPTO-SPECIFIC parameters
    """
    crypto_symbol = crypto_symbol.upper()
    interval = '1hr'
    
    # ✅ GET CRYPTO-SPECIFIC CONFIG
    if crypto_symbol in TIMEFRAME_CONFIG:
        config = TIMEFRAME_CONFIG[crypto_symbol]
        print(f"\n  [ℹ️] Using optimized config for {crypto_symbol}")
    else:
        # Fallback to ETH config for unknown cryptos
        config = TIMEFRAME_CONFIG['ETH']
        print(f"\n  [⚠️] No specific config for {crypto_symbol}, using default (ETH)")
    
    pair = f"{crypto_symbol}USDT"
    
    print(f"\n{'='*70}")
    print(f"  🚀 Training: {crypto_symbol} - 1HR")
    print(f"{'='*70}")
    print(f"  Configuration: {config['description']}")
    print(f"    Candles: {config['candles']:,}")
    print(f"    Lookback: {config['lookback']}")
    print(f"    Epochs: {config['epochs']}")
    print(f"    Batch Size: {config['batch_size']}")
    
    # Step 1: Fetch data
    print(f"\n  [Step 1/4] Fetching historical data...")
    df = fetch_many_klines(pair, interval, total_needed=config['candles'])
    
    if df.empty:
        print(f"  [✗] Failed to fetch data")
        return None
    
    # Step 2: Validate data
    print(f"\n  [Step 2/4] Validating data quality...")
    df = validate_training_data(df, crypto_symbol, interval)
    if df is None:
        print(f"  [✗] Data validation failed")
        return None
    
    # Step 3: Check sufficient data
    min_required = config['lookback'] + 500
    if len(df) < min_required:
        print(f"  [✗] Need {min_required:,} rows, got {len(df):,}")
        return None
    
    # Step 4: Train model
    print(f"\n  [Step 3/4] Training neural network...")
    print(f"  This may take 10-20 minutes...\n")
    
    model = CryptoPricePredictionModel(crypto_symbol, models_dir=MODELS_DIR)
    
    try:
        result = model.train_model(
            df,
            timeframe=interval,
            lookback=config['lookback'],
            forecast_steps=1,
            epochs=config['epochs'],
            batch_size=config['batch_size']
        )
    except Exception as e:
        print(f"  [✗] Training exception: {e}")
        import traceback
        traceback.print_exc()
        return None
    
    # Step 5: Report results
    print(f"\n  [Step 4/4] Evaluating model performance...")
    
    if result and result.get('success'):
        metrics = result['metrics']
        r2 = metrics['r2']
        mape = metrics['mape']
        dir_acc = metrics.get('directional_accuracy_percent', 0)
        
        print(f"\n  {'='*70}")
        print(f"  ✅ TRAINING COMPLETE: {crypto_symbol} 1hr")
        print(f"  {'='*70}")
        print(f"  Performance Metrics:")
        print(f"    R² Score: {r2:.4f} {'✅ EXCELLENT' if r2 > 0.8 else '✅ GOOD' if r2 > 0.6 else '⚠️ POOR'}")
        print(f"    MAPE: {mape:.2f}%")
        print(f"    Directional Accuracy: {dir_acc:.1f}%")
        print(f"    Within ±1%: {metrics['pct_within_1_percent']:.1f}%")
        print(f"    Within ±2%: {metrics['pct_within_2_percent']:.1f}%")
        print(f"  {'='*70}\n")
        
        # Save summary
        summary_path = os.path.join(MODELS_DIR, crypto_symbol, f'{crypto_symbol}_1hr_summary.txt')
        with open(summary_path, 'w') as f:
            f.write(f"Model: {crypto_symbol} 1hr\n")
            f.write(f"Trained: {pd.Timestamp.now()}\n")
            f.write(f"Configuration: {config['description']}\n")
            f.write(f"Data Points: {len(df):,}\n")
            f.write(f"Candles: {config['candles']:,}\n")
            f.write(f"Lookback: {config['lookback']}\n")
            f.write(f"Epochs: {config['epochs']}\n")
            f.write(f"Batch Size: {config['batch_size']}\n")
            f.write(f"\nR² Score: {r2:.4f}\n")
            f.write(f"MAPE: {mape:.2f}%\n")
            f.write(f"Directional Accuracy: {dir_acc:.1f}%\n")
            f.write(f"\nModel Quality: {'EXCELLENT' if r2 > 0.8 else 'GOOD' if r2 > 0.6 else 'NEEDS IMPROVEMENT'}\n")
        
        return result
    else:
        error_msg = result.get('error', 'Unknown') if result else 'None returned'
        print(f"\n  [✗] Training FAILED: {error_msg}")
        return None

def train_all_cryptos_1hr():
    """Train all cryptos for 1hr timeframe, one at a time"""
    cryptos = ['BTC', 'ETH', 'BNB', 'ADA', 'XRP']
    
    print(f"\n{'#'*70}")
    print(f"  1-HOUR MODEL TRAINING SESSION")
    print(f"{'#'*70}")
    print(f"  Cryptos to train: {', '.join(cryptos)}")
    print(f"  Strategy: Crypto-specific optimized configs")
    print(f"  Expected time: ~15 minutes per crypto")
    print(f"{'#'*70}\n")
    
    results = {}
    for i, crypto in enumerate(cryptos, 1):
        print(f"\n[Training {i}/{len(cryptos)}] Starting {crypto}...")
        
        result = train_single_crypto_1hr(crypto)
        results[crypto] = result
        
        if result and result.get('success'):
            r2 = result['metrics']['r2']
            print(f"✅ {crypto} completed: R²={r2:.4f}")
        else:
            print(f"❌ {crypto} training failed")
        
        # Cooldown between trainings
        if i < len(cryptos):
            print(f"\n⏸️  Cooling down for 5 seconds before next model...")
            time.sleep(5)
    
    # Final summary
    print(f"\n\n{'#'*70}")
    print(f"  FINAL SUMMARY - 1HR MODELS")
    print(f"{'#'*70}\n")
    
    excellent = []
    good = []
    poor = []
    failed = []
    
    for crypto, result in results.items():
        if result and result.get('success'):
            r2 = result['metrics']['r2']
            mape = result['metrics']['mape']
            if r2 > 0.8:
                excellent.append(f"{crypto} (R²={r2:.3f}, MAPE={mape:.2f}%)")
            elif r2 > 0.6:
                good.append(f"{crypto} (R²={r2:.3f}, MAPE={mape:.2f}%)")
            else:
                poor.append(f"{crypto} (R²={r2:.3f}, MAPE={mape:.2f}%)")
        else:
            failed.append(crypto)
    
    print(f"  ✅ Excellent (R² > 0.8): {len(excellent)}")
    for m in excellent:
        print(f"     • {m}")
    
    if good:
        print(f"\n  ✓ Good (R² 0.6-0.8): {len(good)}")
        for m in good:
            print(f"     • {m}")
    
    if poor:
        print(f"\n  ⚠️  Poor (R² < 0.6): {len(poor)}")
        for m in poor:
            print(f"     • {m}")
    
    if failed:
        print(f"\n  ❌ Failed: {len(failed)}")
        for m in failed:
            print(f"     • {m}")
    
    print(f"\n{'#'*70}\n")
    
    return results

if __name__ == '__main__':
    # Check command line arguments
    if len(sys.argv) > 1:
        # Train single crypto: python3 train_model.py BTC
        crypto = sys.argv[1].upper()
        print(f"\n[Single Crypto Training Mode]")
        print(f"Training: {crypto}")
        train_single_crypto_1hr(crypto)
    else:
        # Train all cryptos
        print(f"\n[Batch Training Mode]")
        print(f"Training all cryptos sequentially...")
        train_all_cryptos_1hr()
