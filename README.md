# CryptoVision

A full-stack cryptocurrency trading platform with ML-based price prediction. Built to actually predict crypto prices and execute trades in real-time, not just display market data.

## What This Does

CryptoVision is built around one core idea: **predict crypto prices accurately and trade on those predictions**. The system combines:

- Real-time crypto price tracking via APIs
- LSTM neural networks for price prediction (targeting 1 hour interval)
- A React frontend for visual trading and portfolio management
- Node.js/Express backend handling authentication, API routing, and order execution
- Solidity smart contracts for on-chain Ethereum transactions
- MySQL database storing historical data and user activity

Currently working towards 80%+ prediction accuracy on 1 hour timeframe. Previous best was 52% — scaling up training data and tuning hyperparameters now.

## Tech Stack

**Frontend**
- React.js with modern hooks and context API
- Responsive UI for desktop/mobile trading dashboards

**Backend**
- Node.js + Express.js
- RESTful API endpoints for price data, user auth, trading operations
- Async request handling with proper error management

**Machine Learning**
- Python with TensorFlow/Keras
- LSTM layers for time-series prediction
- NumPy/Pandas for data preprocessing
- Training on historical data

**Blockchain**
- Solidity smart contracts for Ethereum transactions
- Ganache for local test network
- Web3.js for contract interaction from backend
- Truffle for smart contract compilation and migration

**Database**
- MySQL for user data, historical prices, trade logs
- Structured to handle high-frequency price updates

**DevOps**
- Git for version control
- Docker for containerization (in progress)

## Getting Started

### Prerequisites

Install all required tools before starting:

- **Node.js v18** or higher
- **npm** (comes with Node.js)
- **MySQL Server**
- **Python 3.9** or higher
- **pip** (Python package manager)
- **Ganache GUI** (local blockchain)
- **Truffle** (smart contract framework)

### Step-by-Step Installation

#### Step 1: Install Truffle Globally
```bash
npm install -g truffle
```

#### Step 2: Create & Configure the Database

**Using MySQL CLI:**
```bash
mysql -u root -p
```

In MySQL prompt:
```sql
CREATE DATABASE cryptovisiondb;
SHOW DATABASES;  # Verify it was created
EXIT;
```

#### Step 3: Extract the Project
```bash
git clone https://github.com/Jainil1010/Crypto-Vision.git
cd Crypto-Vision
```

#### Step 4: Configure the .env File

Inside the `server` folder, create or edit `.env` file with:

```env
# Server Configuration
PORT=5000

# Database Configuration
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=cryptovisiondb

# JWT Configuration
JWT_SECRET=your_secret_key
JWT_EXPIRE=7d

# Blockchain Configuration
GANACHE_URL=http://127.0.0.1:7545
NETWORK_ID=5777

# Deployer Account (from Ganache)
DEPLOYER_PRIVATE_KEY=your_private_key
CONTRACT_ADDRESS=your_wallet_address
GAS_LIMIT=6721975
GAS_PRICE=20000000000

# Platform Wallet (First account in Ganache)
PLATFORM_ETH_ADDRESS=your_wallet_address
PLATFORM_PRIVATE_KEY=your_private_key
FRONTEND_URL=http://localhost:3000

# Additional Wallets (2nd, 3rd, 4th accounts from Ganache)
WALLET_ADDRESS_2=2nd_wallet_address_ganache
WALLET_PRIVATE_KEY_2=2nd_private_key_ganache

WALLET_ADDRESS_3=3rd_wallet_address_ganache
WALLET_PRIVATE_KEY_3=3rd_private_key_ganache

WALLET_ADDRESS_4=4th_wallet_address_ganache
WALLET_PRIVATE_KEY_4=4th_private_key_ganache
```

#### Step 5: Start Ganache

Open **Ganache GUI** and configure:
- **RPC Server**: `http://127.0.0.1:7545`
- **Network ID**: `5777`

Once started, **copy the first account's private key** — you'll need it in the next step.

#### Step 6: Compile & Deploy Smart Contracts

Navigate to the blockchain folder:
```bash
cd server/blockchain
```

Edit `truffle-config.js` and update Ganache configuration:
```javascript
ganache: {
  host: "127.0.0.1",
  port: 7545,
  network_id: 5777,
  gas: 6721975,
  gasPrice: 20000000000,
  from: "0x5c..."  // Replace with your first Ganache account address
}
```

Install dependencies and compile:
```bash
npm install
truffle compile
```

Deploy the contract:
```bash
truffle migrate --network ganache
```

You should see:
```
Contract deployed at 0xABC123DEF...
```

**Copy that contract address and paste it into your `.env` file** as `CONTRACT_ADDRESS`.

#### Step 7: Setup Python Environment

Inside the `server` folder:
```bash
python -m venv venv
```

Activate the virtual environment:

**Linux/macOS:**
```bash
source venv/bin/activate
```

**Windows:**
```bash
venv\Scripts\activate
```

#### Step 8: Install Python Dependencies

```bash
pip install -r requirements.txt
```

#### Step 9: Train the ML Model

```bash
python train_model.py
```

This will:
- Load historical crypto price data
- Preprocess and scale the data
- Train the LSTM model for price prediction

#### Step 10: Start the Backend Server

Inside the `server` folder:
```bash
npm install
npm run dev
```

Server will start at `http://localhost:5000`

#### Step 11: Start the Frontend

In a new terminal window, navigate to the `client` folder:
```bash
cd client
npm install
npm start
```

Frontend will start at `http://localhost:3000`

**That's it!** Your CryptoVision platform should now be running locally.

## Project Structure

```
Crypto-Vision/
├── client/                    # React frontend
│   ├── src/
│   │   ├── components/       # Reusable UI components
│   │   ├── pages/            # Page-level components
│   │   ├── hooks/            # Custom React hooks
│   │   └── App.js
│   └── package.json
│
├── server/                    # Node.js/Express backend
│   ├── blockchain/           # Truffle smart contracts
│   │   ├── contracts/        # Solidity contracts
│   │   ├── migrations/       # Deployment scripts
│   │   └── truffle-config.js # Blockchain config
│   ├── routes/               # API endpoints
│   ├── controllers/          # Request handlers
│   ├── models/               # Database schemas
│   ├── middleware/           # Auth, validation
│   ├── venv/                 # Python virtual environment
│   ├── train_model.py        # LSTM model training
│   ├── price_prediction.py   # Price Prediction Model
│   ├── .env                  # Environment variables
│   └── server.js
```

## Key Features

**Price Prediction**
- LSTM model trained on historical price data
- Predicts closing prices for 1 hour interval
- Inputs: open, high, low, close, volume
- Currently being optimized for higher accuracy

**User Authentication**
- JWT-based auth
- Secure password hashing
- Session management

**Trading Dashboard**
- Real-time price charts
- Portfolio overview with current holdings
- Trade execution interface
- Historical trade logs

**Smart Contract Integration**
- Execute Ethereum transactions directly
- Connected to Ganache test network (can be swapped to testnet/mainnet)
- Handles wallet interactions

**Data Management**
- Fetches crypto prices from public APIs
- Stores historical data for model training
- Cleans and preprocesses time-series data

## Model Performance

Current status (as of last training):
- **Accuracy**: 400-50% on 1 hour predictions
- **Target**: 65%+ accuracy
- **Data**: ~6 months of historical data
- **Model**: LSTM with 2 layers, dropout regularization

Known issues to fix:
- Occasional negative price predictions (post-processing needed)
- Training time vs. prediction window trade-off
- Feature engineering for volatility indicators

## API Endpoints (Quick Reference)

```
POST   /api/auth/register         Register new user
POST   /api/auth/login            User login
GET    /api/prices/current        Get latest prices
GET    /api/prices/history/:coin  Get historical data
POST   /api/predict               Get price predictions
POST   /api/trades/execute        Execute a trade
GET    /api/user/portfolio        Get user portfolio
```

## Development Notes

- Use `.env.example` as reference for environment variables (included in repo)
- Database migrations run automatically on backend startup
- ML model expects data in specific CSV format — see `data/README.md`
- Smart contract deployment scripts in `server/blockchain/migrations/`
- React dev server proxies API calls to `http://localhost:5000`
- Always keep Ganache running when testing blockchain features

## Troubleshooting

**Port already in use?**
```bash
# Change PORT in .env or kill process on port 5000
lsof -i :5000  # Check what's using the port (Linux/Mac)
netstat -ano | findstr :5000  # Windows
```

**MySQL connection issues?**
Make sure MySQL is running and credentials in `.env` match your setup.

**Model predictions way off?**
Try retraining with more recent data. The market's patterns change — old models need fresh training data.

**Ganache transactions failing?**
Check that you have test ETH. Make sure Ganache is running on `http://127.0.0.1:7545` with Network ID `5777`.

**Truffle compilation errors?**
Make sure you're in the `server/blockchain` folder and have run `npm install` there.

**Python virtual environment not activating?**
Try using the full path: `source venv/bin/activate` on Linux/Mac or `.\venv\Scripts\activate` on Windows.

## Future Improvements

- [ ] Add technical indicators (RSI, MACD, Bollinger Bands) to model inputs
- [ ] Multi-timeframe predictions (4h, daily)
- [ ] WebSocket for real-time price updates instead of polling
- [ ] Redis caching for frequently accessed data
- [ ] Docker containerization for deployment
- [ ] More robust error handling and logging
- [ ] Unit tests for critical trading logic

## Contributing

This is a personal project for learning, but if you spot bugs or have suggestions, feel free to open an issue or reach out.

## License

MIT License — use this code however you want.

---

**Built in Mumbai, late nights, with way too much coffee.**

Questions? Open an issue or check the project logs for context on what was built when.