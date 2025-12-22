import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { 
  PieChart, 
  TrendingUp, 
  TrendingDown,
  DollarSign,
  Activity,
  Download,
  RefreshCw,
  Eye,
  EyeOff
} from 'lucide-react';
import { PieChart as RechartsPie, Pie, Cell, ResponsiveContainer, Tooltip } from 'recharts';
import axios from 'axios';
import { toast } from 'react-toastify';
import './Portfolio.css';

const Portfolio = () => {
  const [loading, setLoading] = useState(true);
  const [portfolioData, setPortfolioData] = useState(null);
  const [transactions, setTransactions] = useState([]);
  const [showBalance, setShowBalance] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const COLORS = ['#6366f1', '#8b5cf6', '#ec4899', '#f59e0b', '#10b981', '#3b82f6', '#ef4444', '#8b5cf6'];

  useEffect(() => {
    fetchPortfolioData();
  }, []);

  const fetchPortfolioData = async () => {
    try {
      setLoading(true);
      
      // Fetch portfolio balance
      const balanceRes = await axios.get('/api/v1/trading/balances');
      setPortfolioData(balanceRes.data.data);

      // Fetch transactions
      const txRes = await axios.get('/api/v1/trading/transactions');
      setTransactions(txRes.data.data.transactions);

      setLoading(false);
    } catch (error) {
      console.error('Error fetching portfolio data:', error);
      toast.error('Failed to load portfolio data');
      setLoading(false);
    }
  };

  const handleRefresh = async () => {
    setRefreshing(true);
    await fetchPortfolioData();
    setTimeout(() => setRefreshing(false), 1000);
    toast.success('Portfolio refreshed successfully!');
  };

  const exportTransactions = () => {
    // Convert transactions to CSV
    const headers = ['Date', 'Type', 'Cryptocurrency', 'Amount', 'Price', 'Total'];
    const rows = transactions.map(tx => [
      new Date(tx.created_at).toLocaleDateString(),
      tx.type.toUpperCase(),
      tx.crypto_symbol,
      tx.amount,
      tx.price,
      (parseFloat(tx.amount) * parseFloat(tx.price)).toFixed(2)
    ]);

    const csvContent = [
      headers.join(','),
      ...rows.map(row => row.join(','))
    ].join('\n');

    const blob = new Blob([csvContent], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `portfolio-transactions-${new Date().toISOString().split('T')[0]}.csv`;
    a.click();
    
    toast.success('Transactions exported successfully!');
  };

  const chartData = portfolioData?.cryptoBalances?.map((holding, index) => ({
    name: holding.symbol,
    value: parseFloat(holding.value),
    percentage: parseFloat(holding.percentage)
  })) || [];

  if (loading) {
    return (
      <div className="portfolio-loading">
        <div className="spinner"></div>
        <p>Loading portfolio...</p>
      </div>
    );
  }

  return (
    <div className="portfolio-container">
      {/* Header */}
      <motion.div 
        className="portfolio-header"
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
      >
        <div className="header-content">
          <h1>Your Portfolio</h1>
          <p>Track your cryptocurrency investments with real-time valuations</p>
        </div>
        
        <div className="header-actions">
          <button className="action-btn" onClick={handleRefresh} disabled={refreshing}>
            <RefreshCw className={refreshing ? 'spinning' : ''} />
            Refresh
          </button>
          <button className="action-btn" onClick={exportTransactions}>
            <Download />
            Export
          </button>
        </div>
      </motion.div>

      {/* Portfolio Summary */}
      <div className="portfolio-summary">
        <motion.div 
          className="summary-card total-value"
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.1 }}
        >
          <div className="summary-icon">
            <DollarSign />
          </div>
          <div className="summary-content">
            <p className="summary-label">Total Portfolio Value</p>
            <div className="value-container">
              {showBalance ? (
                <h2 className="summary-value">${portfolioData?.totalPortfolioValue || '0.00'}</h2>
              ) : (
                <h2 className="summary-value">••••••</h2>
              )}
              <button 
                className="toggle-visibility"
                onClick={() => setShowBalance(!showBalance)}
              >
                {showBalance ? <Eye size={20} /> : <EyeOff size={20} />}
              </button>
            </div>
            <span className="value-change positive">
              <TrendingUp size={16} />
              +5.24% this week
            </span>
          </div>
        </motion.div>

        <motion.div 
          className="summary-card"
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.2 }}
        >
          <div className="summary-icon holdings">
            <PieChart />
          </div>
          <div className="summary-content">
            <p className="summary-label">Total Holdings</p>
            <h2 className="summary-value">{portfolioData?.totalHoldings || 0}</h2>
            <span className="value-info">Cryptocurrencies</span>
          </div>
        </motion.div>

        <motion.div 
          className="summary-card"
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.3 }}
        >
          <div className="summary-icon transactions">
            <Activity />
          </div>
          <div className="summary-content">
            <p className="summary-label">Total Transactions</p>
            <h2 className="summary-value">{transactions.length}</h2>
            <span className="value-info">All time</span>
          </div>
        </motion.div>
      </div>

      {/* Main Content */}
      <div className="portfolio-content">
        {/* Holdings Chart */}
        <motion.div 
          className="portfolio-card chart-card"
          initial={{ opacity: 0, x: -20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.4 }}
        >
          <div className="card-header">
            <h2>Portfolio Allocation</h2>
          </div>
          
          {chartData.length > 0 ? (
            <div className="chart-container">
              <ResponsiveContainer width="100%" height={300}>
                <RechartsPie>
                  <Pie
                    data={chartData}
                    cx="50%"
                    cy="50%"
                    labelLine={false}
                    label={({ name, percentage }) => `${name} ${percentage.toFixed(1)}%`}
                    outerRadius={100}
                    fill="#8884d8"
                    dataKey="value"
                  >
                    {chartData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </RechartsPie>
              </ResponsiveContainer>
              
              <div className="chart-legend">
                {chartData.map((item, index) => (
                  <div key={index} className="legend-item">
                    <div 
                      className="legend-color" 
                      style={{ background: COLORS[index % COLORS.length] }}
                    />
                    <span className="legend-name">{item.name}</span>
                    <span className="legend-value">${item.value.toFixed(2)}</span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="empty-chart">
              <PieChart size={64} />
              <p>No holdings yet</p>
              <span>Start trading to build your portfolio</span>
            </div>
          )}
        </motion.div>

        {/* Holdings List */}
        <motion.div 
          className="portfolio-card holdings-card"
          initial={{ opacity: 0, x: 20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.5 }}
        >
          <div className="card-header">
            <h2>Your Holdings</h2>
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
                <div className="holding-stats">
                  <div className="holding-value">
                    <h4>${holding.value}</h4>
                    <p className="holding-price">${parseFloat(holding.price).toFixed(2)}</p>
                  </div>
                  <div className="holding-percentage">
                    {holding.percentage}%
                  </div>
                </div>
              </div>
            ))}
            
            {(!portfolioData?.cryptoBalances || portfolioData.cryptoBalances.length === 0) && (
              <div className="empty-state">
                <p>No holdings yet</p>
                <span>Start trading to see your portfolio here</span>
              </div>
            )}
          </div>
        </motion.div>
      </div>

      {/* Transaction History */}
      <motion.div 
        className="portfolio-card transactions-card"
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.6 }}
      >
        <div className="card-header">
          <h2>Transaction History</h2>
          <span className="transaction-count">{transactions.length} transactions</span>
        </div>
        
        <div className="transactions-table">
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Type</th>
                <th>Cryptocurrency</th>
                <th>Amount</th>
                <th>Price</th>
                <th>Total</th>
                <th>Change</th>
              </tr>
            </thead>
            <tbody>
              {transactions.map((tx, index) => (
                <tr key={index}>
                  <td>{new Date(tx.created_at).toLocaleDateString()}</td>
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
                  <td>
                    {tx.price_change && (
                      <span className={parseFloat(tx.price_change) >= 0 ? 'positive-change' : 'negative-change'}>
                        {parseFloat(tx.price_change) >= 0 ? '+' : ''}
                        {tx.price_change}%
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          
          {transactions.length === 0 && (
            <div className="empty-state">
              <p>No transactions yet</p>
              <span>Your trading history will appear here</span>
            </div>
          )}
        </div>
      </motion.div>
    </div>
  );
};

export default Portfolio;