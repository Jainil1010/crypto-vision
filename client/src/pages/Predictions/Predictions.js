import React, { useState } from "react";
import toast from "react-hot-toast";
import "./Predictions.css";
import axios from "axios";
import CryptoIcon from '../../components/CryptoIcon.js';
import ResultsCard from '../../components/ResultsCard.js';

// Main Predictions Page Component
function Predictions() {
  const [selectedCrypto, setSelectedCrypto] = useState("BTC");
  const [selectedTimeframe, setSelectedTimeframe] = useState("1hr");
  const [prediction, setPrediction] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const cryptos = [
    { symbol: "BTC", label: "Bitcoin" },
    { symbol: "ETH", label: "Ethereum" },
    { symbol: "BNB", label: "Binance" },
    { symbol: "XRP", label: "Ripple" },
    { symbol: "ADA", label: "Cardano" },
  ];

  // Updated timeframes for longer predictions
  const timeframes = [
    { value: "1hr", label: "1 Hour", description: "Long-term" },
  ];

  const handlePredict = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setPrediction(null);

    try {
      const response = await axios.get(
        `/api/v1/predictions/${selectedCrypto}/${selectedTimeframe}`,
        { timeout: 30000 } // 30 second timeout
      );

      const data = response.data;

      if (data.success) {
        setPrediction(data);
        toast.success(`Prediction generated for ${selectedCrypto}`);
      } else {
        throw new Error(data.error || "Prediction failed");
      }
    } catch (err) {
      const errorMessage =
        err.response?.data?.error || err.message || "An error occurred";
      setError(errorMessage);
      toast.error(errorMessage);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="predictions-page">
      <div className="predictions-header">
        <h1>AI Price Predictions</h1>
        <p className="subtitle">
          LSTM-powered cryptocurrency price forecasting
        </p>
      </div>

      <div className="predictions-container">
        <div className="card form-card">
          <h2>Select Cryptocurrency</h2>
          <div className="crypto-selector">
            {cryptos.map((crypto) => (
              <CryptoIcon
                key={crypto.symbol}
                symbol={crypto.symbol}
                label={crypto.label}
                isActive={selectedCrypto === crypto.symbol}
                onClick={setSelectedCrypto}
              />
            ))}
          </div>

          <form onSubmit={handlePredict}>
            <div className="form-group">
              <label htmlFor="timeframe" className="form-label">
                Prediction Timeframe
              </label>
              <select
                id="timeframe"
                className="form-control"
                value={selectedTimeframe}
                onChange={(e) => setSelectedTimeframe(e.target.value)}
              >
                {timeframes.map((tf) => (
                  <option key={tf.value} value={tf.value}>
                    {tf.label} {tf.description && `- ${tf.description}`}
                  </option>
                ))}
              </select>
            </div>

            <button
              type="submit"
              className="btn btn--primary btn--full-width"
              disabled={loading}
            >
              {loading ? "Analyzing..." : "Get Prediction"}
            </button>
          </form>
        </div>

        <ResultsCard prediction={prediction} loading={loading} error={error} />
      </div>
    </div>
  );
}

export default Predictions;