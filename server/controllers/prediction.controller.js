import { spawn } from 'child_process';
import axios from 'axios';
import path from 'path';
import { fileURLToPath } from 'url';
import fs from 'fs';

// Configuration
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const PYTHON_SCRIPT = path.join(__dirname, '..', 'price_prediction.py');
const VENV_PYTHON_PATHS = [
  path.join(__dirname, '..', 'venv', 'bin', 'python3'),
  path.join(__dirname, '..', 'venv', 'bin', 'python'),
  path.join(__dirname, '..', 'venv', 'Scripts', 'python.exe'),
];

const PYTHON_VENV = VENV_PYTHON_PATHS.find(p => fs.existsSync(p));
const BINANCE_API = 'https://api.binance.com/api/v3/klines';

// Updated timeframe mapping
const TIMEFRAME_MAP = {
  '1hr': '1h'
};

// ✅ FIXED: Match training data amounts
const TIMEFRAME_LIMITS = {
  '1hr': 1000    // ← INCREASED from 800 to 1000
};

// ✅ NEW: Map cryptos to their training data sizes
const CRYPTO_DATA_REQUIREMENTS = {
  'BTC': 2000,    // BTC trained on 15,000 candles - need MORE for lookback
  'ETH': 2000,    // ETH trained on 20,000 candles - need MORE for lookback
  'BNB': 1500,
  'ADA': 1000,
  'XRP': 1000
};

/**
 * Fetch historical data from Binance
 */
async function fetchBinanceData(symbol, timeframe, limit) {
  try {
    const interval = TIMEFRAME_MAP[timeframe];
    if (!interval) {
      throw new Error(`Unsupported timeframe: ${timeframe}`);
    }

    // ✅ NEW: Use crypto-specific data requirements
    const dataLimit = CRYPTO_DATA_REQUIREMENTS[symbol.toUpperCase()] || 
                      TIMEFRAME_LIMITS[timeframe];

    const response = await axios.get(BINANCE_API, {
      params: {
        symbol: `${symbol.toUpperCase()}USDT`,
        interval,
        limit: dataLimit    // ← Use calculated limit
      },
      timeout: 15000
    });

    // Transform Binance data to required format
    const data = response.data.map(candle => ({
      timestamp: candle[0],
      open: parseFloat(candle[1]),
      high: parseFloat(candle[2]),
      low: parseFloat(candle[3]),
      close: parseFloat(candle[4]),
      volume: parseFloat(candle[5])
    }));

    console.log(`✓ Fetched ${data.length} candles for ${symbol} at ${timeframe}`);
    return { success: true, data };
    
  } catch (error) {
    console.error('Binance API error:', error.message);
    return { 
      success: false, 
      error: `Failed to fetch market data: ${error.message}` 
    };
  }
}

/**
 * Execute Python model via child process
 */
function executePythonModel(payload) {
  return new Promise((resolve, reject) => {
    const pythonCommand = PYTHON_VENV || 'python3';
    
    console.log('Executing Python model:', {
      script: PYTHON_SCRIPT,
      python: pythonCommand,
      action: payload.action,
      symbol: payload.crypto_symbol,
      timeframe: payload.timeframe,
      data_points: payload.historical_data.length
    });

    const python = spawn(pythonCommand, [PYTHON_SCRIPT]);
    let stdoutData = '';
    let stderrData = '';

    // Send JSON payload to Python stdin
    python.stdin.write(JSON.stringify(payload));
    python.stdin.end();

    python.stdout.on('data', (data) => {
      stdoutData += data.toString();
    });

    python.stderr.on('data', (data) => {
      stderrData += data.toString();
    });

    python.on('close', (code) => {
      if (code !== 0) {
        console.error('Python stderr:', stderrData);
        return reject(new Error(`Model execution failed (exit code ${code})`));
      }

      try {
        const result = JSON.parse(stdoutData);
        resolve(result);
      } catch (error) {
        console.error('Failed to parse Python output:', stdoutData);
        reject(new Error('Invalid response from prediction model'));
      }
    });

    python.on('error', (error) => {
      reject(new Error(`Failed to start Python process: ${error.message}`));
    });
  });
}

/**
 * Predict cryptocurrency price
 */
export const predictPrice = async (req, res) => {
  try {
    const { symbol, timeframe } = req.params;

    // Validate inputs
    if (!symbol || !timeframe) {
      return res.status(400).json({
        success: false,
        error: 'Symbol and timeframe are required'
      });
    }

    // Validate timeframe
    if (!TIMEFRAME_MAP[timeframe]) {
      return res.status(400).json({
        success: false,
        error: `Invalid timeframe. Supported: ${Object.keys(TIMEFRAME_MAP).join(', ')}`
      });
    }

    // Fetch historical data with crypto-specific limits
    const dataResult = await fetchBinanceData(symbol, timeframe);
    if (!dataResult.success) {
      return res.status(500).json({
        success: false,
        error: dataResult.error
      });
    }

    // ✅ NEW: Validate we have enough data
    const minRequired = 300;  // Minimum for any model
    if (dataResult.data.length < minRequired) {
      return res.status(500).json({
        success: false,
        error: `Insufficient data: got ${dataResult.data.length}, need ${minRequired}`
      });
    }

    // Prepare payload for Python model
    const payload = {
      action: 'predict',
      crypto_symbol: symbol.toUpperCase(),
      timeframe,
      historical_data: dataResult.data
    };

    // Execute Python model
    const prediction = await executePythonModel(payload);

    // Check if prediction was successful
    if (!prediction.success) {
      return res.status(500).json({
        success: false,
        error: prediction.error || 'Prediction failed'
      });
    }

    // ✅ NEW: Validate prediction is positive
    if (prediction.predicted_price <= 0) {
      return res.status(500).json({
        success: false,
        error: `Invalid prediction (negative/zero price): ${prediction.predicted_price}`
      });
    }

    // Return successful prediction
    res.json({
      success: true,
      symbol: symbol.toUpperCase(),
      timeframe,
      current_price: dataResult.data[dataResult.data.length - 1].close,
      predicted_price: prediction.predicted_price,
      confidence: prediction.confidence,
      volatility: prediction.volatility,
      data_points_used: dataResult.data.length  // ✅ NEW: Show how many candles used
    });

  } catch (error) {
    console.error('Prediction error:', error);
    res.status(500).json({
      success: false,
      error: error.message || 'Internal server error'
    });
  }
};
