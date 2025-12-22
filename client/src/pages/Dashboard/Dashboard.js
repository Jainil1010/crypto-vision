import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { 
  TrendingUp, 
  TrendingDown, 
  DollarSign, 
  Activity,
  PieChart,
  BarChart3,
  ArrowUpRight,
  ArrowDownRight,
  Wallet
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import axios from 'axios';
import './Dashboard.css';

const Dashboard = () => {
  const { user } = useAuth();
  const [loading, setLoading] = useState(true);
  const [portfolioData, setPortfolioData] = useState(null);
  const [marketData, setMarketData] = useState([]);
  const [recentTransactions, setRecentTransactions] = useState([]);

  useEffect(() => {
    fetchDashboardData();
  }, []);

  const fetchDashboardData = async () => {
    try {
      setLoading(true);
      
      // Fetch portfolio balance
      const balanceRes = await axios.get('/api/v1/trading/balances');
      setPortfolioData(balanceRes.data.data);

      // Fetch market overview
      const marketRes = await axios.get('/api/v1/trading/market/overview');
      setMarketData(marketRes.data.data.markets.slice(0, 6));

      // Fetch recent transactions
      const txRes = await axios.get('/api/v1/trading/transactions');
      setRecentTransactions(txRes.data.data.transactions.slice(0, 5));

      setLoading(false);
    } catch (error) {
      console.error('Error fetching dashboard data:', error);
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="dashboard-loading">
        <div className="spinner"></div>
        <p>Loading dashboard...</p>
      </div>
    );
  }

  return (
    <div className="dashboard-container">
      {/* Welcome Section */}
      <motion.div 
        className="welcome-section"
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
      >
        <div className="welcome-content">
          <h1>Welcome back, {user?.name}! 👋</h1>
          <p>Here's what's happening with your crypto portfolio today.</p>
        </div>
      </motion.div>

      {/* Stats Cards */}
      <div className="stats-grid">
        <motion.div 
          className="stat-card"
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 }}
        >
          <div className="stat-icon portfolio">
            <DollarSign />
          </div>
          <div className="stat-content">
            <p className="stat-label">Total Portfolio Value</p>
            <h3 className="stat-value">${portfolioData?.totalPortfolioValue || '0.00'}</h3>
            <span className="stat-change positive">
              <ArrowUpRight size={16} />
              +2.45% today
            </span>
          </div>
        </motion.div>

        <motion.div 
          className="stat-card"
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2 }}
        >
          <div className="stat-icon holdings">
            <PieChart />
          </div>
          <div className="stat-content">
            <p className="stat-label">Total Holdings</p>
            <h3 className="stat-value">{portfolioData?.totalHoldings || 0}</h3>
            <span className="stat-info">Cryptocurrencies</span>
          </div>
        </motion.div>

        <motion.div 
          className="stat-card"
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3 }}
        >
          <div className="stat-icon wallet">
            <Wallet />
          </div>
          <div className="stat-content">
            <p className="stat-label">Native ETH Balance</p>
            <h3 className="stat-value">{parseFloat(portfolioData?.nativeEthBalance || 0).toFixed(4)} ETH</h3>
            <span className="stat-info">Available for trading</span>
          </div>
        </motion.div>

        <motion.div 
          className="stat-card"
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.4 }}
        >
          <div className="stat-icon activity">
            <Activity />
          </div>
          <div className="stat-content">
            <p className="stat-label">24h Volume</p>
            <h3 className="stat-value">$12,456</h3>
            <span className="stat-change negative">
              <ArrowDownRight size={16} />
              -1.2% today
            </span>
          </div>
        </motion.div>
      </div>

      {/* Main Content Grid */}
      <div className="dashboard-content">
        {/* Portfolio Holdings */}
        <motion.div 
          className="dashboard-card portfolio-holdings"
          initial={{ opacity: 0, x: -20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.5 }}
        >
          <div className="card-header">
            <h2>Your Holdings</h2>
            <button className="view-all-btn">View All</button>
          </div>
          <div className="holdings-list">
            {portfolioData?.cryptoBalances?.map((holding, index) => (
              <div key={index} className="holding-item">
                <div className="holding-info">
                  <div className="crypto-icon">{holding.symbol.charAt(0)}</div>
                  <div className="crypto-details">
                    <h4>{holding.name}</h4>
                    <p>{holding.balance} {holding.symbol}</p>
                  </div>
                </div>
                <div className="holding-value">
                  <h4>${holding.value}</h4>
                  <p className="percentage">{holding.percentage}%</p>
                </div>
              </div>
            ))}
            {(!portfolioData?.cryptoBalances || portfolioData.cryptoBalances.length === 0) && (
              <div className="empty-state">
                <p>No holdings yet. Start trading to build your portfolio!</p>
              </div>
            )}
          </div>
        </motion.div>

        {/* Market Trends */}
        <motion.div 
          className="dashboard-card market-trends"
          initial={{ opacity: 0, x: 20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.6 }}
        >
          <div className="card-header">
            <h2>Market Trends</h2>
            <button className="view-all-btn">View All</button>
          </div>
          <div className="market-list">
            {marketData.map((crypto, index) => (
              <div key={index} className="market-item">
                <div className="market-info">
                  <div className="crypto-icon">{crypto.symbol.charAt(0)}</div>
                  <div className="crypto-details">
                    <h4>{crypto.name}</h4>
                    <p>{crypto.symbol}</p>
                  </div>
                </div>
                <div className="market-stats">
                  <h4>${parseFloat(crypto.price).toFixed(2)}</h4>
                  <p className={parseFloat(crypto.changePercent) >= 0 ? 'positive' : 'negative'}>
                    {parseFloat(crypto.changePercent) >= 0 ? (
                      <TrendingUp size={14} />
                    ) : (
                      <TrendingDown size={14} />
                    )}
                    {Math.abs(parseFloat(crypto.changePercent)).toFixed(2)}%
                  </p>
                </div>
              </div>
            ))}
          </div>
        </motion.div>
      </div>

      {/* Recent Transactions */}
      <motion.div 
        className="dashboard-card recent-transactions"
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.7 }}
      >
        <div className="card-header">
          <h2>Recent Transactions</h2>
          <button className="view-all-btn">View All</button>
        </div>
        <div className="transactions-table">
          <table>
            <thead>
              <tr>
                <th>Type</th>
                <th>Cryptocurrency</th>
                <th>Amount</th>
                <th>Price</th>
                <th>Total</th>
                <th>Date</th>
              </tr>
            </thead>
            <tbody>
              {recentTransactions.map((tx, index) => (
                <tr key={index}>
                  <td>
                    <span className={`transaction-type ${tx.type}`}>
                      {tx.type.toUpperCase()}
                    </span>
                  </td>
                  <td>
                    <div className="crypto-cell">
                      <div className="crypto-icon-small">{tx.crypto_symbol.charAt(0)}</div>
                      {tx.crypto_symbol}
                    </div>
                  </td>
                  <td>{parseFloat(tx.amount).toFixed(8)}</td>
                  <td>${parseFloat(tx.price).toFixed(2)}</td>
                  <td>${(parseFloat(tx.amount) * parseFloat(tx.price)).toFixed(2)}</td>
                  <td>{new Date(tx.created_at).toLocaleDateString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {(!recentTransactions || recentTransactions.length === 0) && (
            <div className="empty-state">
              <p>No transactions yet. Start trading to see your history!</p>
            </div>
          )}
        </div>
      </motion.div>
    </div>
  );
};

export default Dashboard;