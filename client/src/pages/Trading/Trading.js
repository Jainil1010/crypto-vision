import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { 
  Search, 
  TrendingUp, 
  TrendingDown,
  ArrowUpDown,
  ShoppingCart,
  DollarSign,
  AlertCircle
} from 'lucide-react';
import axios from 'axios';
import toast from "react-hot-toast";
import './Trading.css';

const Trading = () => {
  const [cryptoList, setCryptoList] = useState([]);
  const [filteredCryptos, setFilteredCryptos] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [selectedCrypto, setSelectedCrypto] = useState(null);
  const [tradeType, setTradeType] = useState('buy');
  const [amount, setAmount] = useState('');
  const [totalValue, setTotalValue] = useState(0);
  const [showModal, setShowModal] = useState(false);
  const [processing, setProcessing] = useState(false);

  useEffect(() => {
    fetchCryptoList();
  }, []);

  useEffect(() => {
    if (searchQuery) {
      const filtered = cryptoList.filter(crypto => 
        crypto.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        crypto.symbol.toLowerCase().includes(searchQuery.toLowerCase())
      );
      setFilteredCryptos(filtered);
    } else {
      setFilteredCryptos(cryptoList);
    }
  }, [searchQuery, cryptoList]);

  useEffect(() => {
    if (amount && selectedCrypto) {
      setTotalValue(parseFloat(amount) * parseFloat(selectedCrypto.price));
    } else {
      setTotalValue(0);
    }
  }, [amount, selectedCrypto]);

  const fetchCryptoList = async () => {
    try {
      setLoading(true);
      const response = await axios.get('/api/v1/trading/cryptocurrencies');
      setCryptoList(response.data.data.cryptocurrencies);
      setFilteredCryptos(response.data.data.cryptocurrencies);
      setLoading(false);
    } catch (error) {
      console.error('Error fetching cryptocurrencies:', error);
      toast.error('Failed to load cryptocurrencies');
      setLoading(false);
    }
  };

  const openTradeModal = (crypto, type) => {
    setSelectedCrypto(crypto);
    setTradeType(type);
    setAmount('');
    setTotalValue(0);
    setShowModal(true);
  };

  const closeModal = () => {
    setShowModal(false);
    setSelectedCrypto(null);
    setAmount('');
    setTotalValue(0);
  };

  const handleTrade = async () => {
    if (!amount || parseFloat(amount) <= 0) {
      toast.error('Please enter a valid amount');
      return;
    }

    try {
      setProcessing(true);
      const endpoint = tradeType === 'buy' ? '/api/v1/trading/buy' : '/api/v1/trading/sell';
      const payload = tradeType === 'buy' 
        ? { cryptoSymbol: selectedCrypto.symbol, amount: parseFloat(amount), ethValue: totalValue.toFixed(2) }
        : { cryptoSymbol: selectedCrypto.symbol, amount: parseFloat(amount) };

      const response = await axios.post(endpoint, payload);
      
      if (response.data.success) {
        toast.success(`Successfully ${tradeType === 'buy' ? 'purchased' : 'sold'} ${amount} ${selectedCrypto.symbol}!`);
        closeModal();
        fetchCryptoList();
      }
    } catch (error) {
      console.error('Trade error:', error);
      toast.error(error.response?.data?.message || `Failed to ${tradeType} cryptocurrency`);
    } finally {
      setProcessing(false);
    }
  };

  if (loading) {
    return (
      <div className="trading-loading">
        <div className="spinner"></div>
        <p>Loading market data...</p>
      </div>
    );
  }

  return (
    <div className="trading-container">
      {/* Header */}
      <motion.div 
        className="trading-header"
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
      >
        <div className="header-content">
          <h1>Cryptocurrency Trading</h1>
          <p>Trade cryptocurrencies with real-time market prices powered by Binance</p>
        </div>
        
        <div className="search-bar">
          <Search className="search-icon" />
          <input
            type="text"
            placeholder="Search cryptocurrencies..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
      </motion.div>

      {/* Crypto Grid */}
      <div className="crypto-grid">
        {filteredCryptos.map((crypto, index) => (
          <motion.div
            key={crypto.symbol}
            className="crypto-card"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.05 }}
          >
            <div className="crypto-card-header">
              <div className="crypto-info">
                <div className="crypto-icon">{crypto.symbol.charAt(0)}</div>
                <div className="crypto-details">
                  <h3>{crypto.name}</h3>
                  <p>{crypto.symbol}</p>
                </div>
              </div>
              <div className="crypto-trend">
                {parseFloat(crypto.price) >= 0 ? (
                  <TrendingUp className="trend-icon up" />
                ) : (
                  <TrendingDown className="trend-icon down" />
                )}
              </div>
            </div>

            <div className="crypto-price">
              <h2>${parseFloat(crypto.price).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</h2>
              <p className="price-source">Real-time from Binance</p>
            </div>

            <div className="crypto-actions">
              <button 
                className="trade-btn buy-btn"
                onClick={() => openTradeModal(crypto, 'buy')}
              >
                <ShoppingCart size={18} />
                Buy
              </button>
              <button 
                className="trade-btn sell-btn"
                onClick={() => openTradeModal(crypto, 'sell')}
              >
                <DollarSign size={18} />
                Sell
              </button>
            </div>
          </motion.div>
        ))}
      </div>

      {/* Trade Modal */}
      {showModal && (
        <div className="modal-overlay" onClick={closeModal}>
          <motion.div 
            className="trade-modal"
            onClick={(e) => e.stopPropagation()}
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
          >
            <div className="modal-header">
              <h2>{tradeType === 'buy' ? 'Buy' : 'Sell'} {selectedCrypto.name}</h2>
              <button className="close-btn" onClick={closeModal}>×</button>
            </div>

            <div className="modal-body">
              <div className="crypto-preview">
                <div className="crypto-icon large">{selectedCrypto.symbol.charAt(0)}</div>
                <div className="crypto-info">
                  <h3>{selectedCrypto.name}</h3>
                  <p>{selectedCrypto.symbol}</p>
                </div>
              </div>

              <div className="current-price">
                <span>Current Price:</span>
                <strong>${parseFloat(selectedCrypto.price).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</strong>
              </div>

              <div className="trade-form">
                <div className="form-group">
                  <label>Amount ({selectedCrypto.symbol})</label>
                  <input
                    type="number"
                    placeholder="0.00"
                    value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                    step="0.00000001"
                    min="0"
                  />
                </div>

                <div className="form-group">
                  <label>Total Value (USD)</label>
                  <div className="total-value">
                    ${totalValue.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                  </div>
                </div>

                <div className="trade-info">
                  <AlertCircle size={16} />
                  <p>
                    {tradeType === 'buy' 
                      ? 'You are buying with real-time market prices from Binance'
                      : 'You are selling at current market prices from Binance'
                    }
                  </p>
                </div>

                <button 
                  className={`confirm-btn ${tradeType}-btn-confirm`}
                  onClick={handleTrade}
                  disabled={processing || !amount || parseFloat(amount) <= 0}
                >
                  {processing ? (
                    <>
                      <div className="btn-spinner"></div>
                      Processing...
                    </>
                  ) : (
                    `Confirm ${tradeType === 'buy' ? 'Purchase' : 'Sale'}`
                  )}
                </button>
              </div>
            </div>
          </motion.div>
        </div>
      )}
    </div>
  );
};

export default Trading;