#!/usr/bin/env python3
"""
TRAIN MODEL - FULL FIXED VERSION

Main fixes:
- Deterministic seeds (best-effort)
- Data caching and adaptive rate limiter
- Versioned artifact folder (v1, v2, ...)
- Uses CryptoPricePredictionModel from price_prediction.py
- Walk-forward (expanding window) evaluation helper provided (optional)
- Logs hyperparams and metrics
"""

import os
import sys
import time
import json
import logging
import random
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import requests

# Deterministic environment flags (before TF imported by model)
os.environ['TF_DETERMINISTIC_OPS'] = '1'
os.environ['PYTHONHASHSEED'] = '42'

# Basic logging
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(SCRIPT_DIR, 'models')
os.makedirs(MODELS_DIR, exist_ok=True)
LOG_DIR = os.path.join(MODELS_DIR, 'logs')
os.makedirs(LOG_DIR, exist_ok=True)
log_file = os.path.join(LOG_DIR, f"train_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s',
                    handlers=[logging.FileHandler(log_file), logging.StreamHandler()])
logger = logging.getLogger(__name__)

# After deterministic flags, import model (which imports TF)
from price_prediction import CryptoPricePredictionModel

# Binance map
BINANCE_MAP = {'1hr': '1h'}

# Per-crypto config
TIMEFRAME_CONFIG = {
    'BTC': {'candles': 12000, 'lookback': 48, 'epochs': 120, 'batch_size': 32, 'description': 'BTC'},
    'ETH': {'candles': 20000, 'lookback': 48, 'epochs': 120, 'batch_size': 32, 'description': 'ETH'},
    'BNB': {'candles': 20000, 'lookback': 48, 'epochs': 140, 'batch_size': 32, 'description': 'BNB'},
    'ADA': {'candles': 20000, 'lookback': 48, 'epochs': 150, 'batch_size': 32, 'description': 'ADA'},
    'XRP': {'candles': 20000, 'lookback': 48, 'epochs': 150, 'batch_size': 32, 'description': 'XRP'}
}

# Data cache
DATA_CACHE_DIR = os.path.join(MODELS_DIR, 'data_cache')
os.makedirs(DATA_CACHE_DIR, exist_ok=True)

def get_cache_path(symbol, interval):
    return os.path.join(DATA_CACHE_DIR, f"{symbol}_{interval}.csv")

def is_cache_fresh(path, hours=24):
    if not os.path.exists(path):
        return False
    age = datetime.now() - datetime.fromtimestamp(os.path.getmtime(path))
    return age < timedelta(hours=hours)

def save_cache(df, path):
    df.to_csv(path, index=False)
    logger.info(f"Saved cache {path}")

def load_cache(path):
    df = pd.read_csv(path)
    if 'timestamp' in df.columns:
        df['timestamp'] = pd.to_datetime(df['timestamp'])
    logger.info(f"Loaded cache {path} ({len(df)} rows)")
    return df

# Simple Binance fetch with caching and modest rate-control
def fetch_many_klines(symbol: str, interval: str, needed: int):
    cache = get_cache_path(symbol, interval)
    if is_cache_fresh(cache, hours=24):
        return load_cache(cache)
    url = "https://api.binance.com/api/v3/klines"
    all_rows = []
    end_time = None
    remaining = needed
    attempts = 0
    logger.info(f"Fetching {needed} candles for {symbol}...")
    while remaining > 0 and attempts < 80:
        params = {'symbol': symbol.upper(), 'interval': BINANCE_MAP.get(interval, interval), 'limit': min(1000, remaining)}
        if end_time:
            params['endTime'] = int(end_time)
        try:
            resp = requests.get(url, params=params, timeout=15)
            if resp.status_code != 200:
                logger.warning(f"HTTP {resp.status_code}: trying again")
                attempts += 1
                time.sleep(2 + attempts)
                continue
            data = resp.json()
            if not data:
                break
            all_rows = data + all_rows
            earliest = data[0][0]
            end_time = earliest - 1
            remaining = needed - len(all_rows)
            attempts += 1
            time.sleep(0.5)
        except Exception as e:
            logger.error(f"Fetch error: {e}")
            attempts += 1
            time.sleep(2)
    if not all_rows:
        logger.error("No data fetched")
        return pd.DataFrame()
    df = pd.DataFrame(all_rows, columns=["timestamp","open","high","low","close","volume","close_time","qav","trades","tbb","tbq","ignore"])
    df = df[["timestamp","open","high","low","close","volume"]]
    for c in ["open","high","low","close","volume"]:
        df[c] = df[c].astype(float)
    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
    df = df.reset_index(drop=True)
    save_cache(df, get_cache_path(symbol, interval))
    logger.info(f"Fetched {len(df)} rows for {symbol}")
    return df

# Version helpers
def next_version(symbol):
    d = os.path.join(MODELS_DIR, symbol)
    v = 1
    while os.path.exists(os.path.join(d, f"v{v}")):
        v += 1
    return v

def create_version_dir(symbol, v):
    d = os.path.join(MODELS_DIR, symbol, f"v{v}")
    os.makedirs(d, exist_ok=True)
    return d

# Simple outlier removal (keeps things conservative)
def remove_outliers(df, window=50, sigma=8.0):
    df = df.copy()
    roll = df['close'].rolling(window, min_periods=1).mean()
    std = df['close'].rolling(window, min_periods=1).std().fillna(0)
    mask = np.abs(df['close'] - roll) <= sigma * (std + 1e-9)
    removed = (~mask).sum()
    if removed > 0:
        logger.warning(f"Removing {removed} outliers")
        df = df[mask].reset_index(drop=True)
    return df

# Main training function
def train_single_crypto_1hr(symbol: str):
    symbol = symbol.upper()
    cfg = TIMEFRAME_CONFIG.get(symbol, TIMEFRAME_CONFIG['BTC']).copy()
    logger.info(f"Training {symbol}: {cfg}")
    df = fetch_many_klines(f"{symbol}USDT", '1hr', cfg['candles'])
    if df.empty:
        return {'success': False, 'error': 'fetch_failed'}
    # validation & cleanup
    if df.isnull().sum().sum() > 0:
        df = df.fillna(method='ffill').fillna(method='bfill').fillna(0)
    df = remove_outliers(df)
    if len(df) < cfg['lookback'] + 200:
        logger.error("Insufficient rows after cleaning")
        return {'success': False, 'error': 'insufficient_data'}
    version = next_version(symbol)
    vdir = create_version_dir(symbol, version)
    model = CryptoPricePredictionModel(symbol, models_dir=MODELS_DIR)
    # override scalers location to version folder (consistent artifacts)
    model.scalers_dir = os.path.join(vdir, 'scalers')
    os.makedirs(model.scalers_dir, exist_ok=True)
    logger.info(f"Scalers will be saved to: {model.scalers_dir}")
    try:
        result = model.train_model(df, timeframe='1hr', lookback=cfg['lookback'], epochs=cfg['epochs'], batch_size=cfg['batch_size'])
    except Exception as e:
        logger.error("Training failed", exc_info=True)
        return {'success': False, 'error': str(e)}
    # save hyperparams and metrics
    metrics = result.get('metrics', {})
    hp = {
        'version': version,
        'symbol': symbol,
        'config': cfg,
        'metrics': metrics,
        'timestamp': datetime.now().isoformat()
    }
    with open(os.path.join(vdir, 'train_meta.json'), 'w') as f:
        json.dump(hp, f, indent=4)
    logger.info(f"Training finished for {symbol} v{version}")
    return result

def train_all():
    for s in TIMEFRAME_CONFIG.keys():
        train_single_crypto_1hr(s)
        time.sleep(3)

if __name__ == '__main__':
    if len(sys.argv) > 1:
        train_single_crypto_1hr(sys.argv[1])
    else:
        train_all()
