import React from "react";

// Results Card Component
const ResultsCard = ({ prediction, loading, error }) => {
  if (loading) {
    return (
      <div className="card results-card loading">
        <div className="spinner"></div>
        <p>Analyzing market data...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="card results-card error">
        <div className="error-icon">⚠️</div>
        <h3>Prediction Failed</h3>
        <p>{error}</p>
      </div>
    );
  }

  if (!prediction) {
    return null;
  }

  const priceChange = prediction.predicted_price - prediction.current_price;
  const percentChange = (
    (priceChange / prediction.current_price) *
    100
  ).toFixed(2);
  const isPositive = priceChange >= 0;

  return (
    <div className="card results-card success">
      <div className="result-header">
        <h3>{prediction.symbol} Price Prediction</h3>
        <span className="timeframe-badge">{prediction.timeframe}</span>
      </div>

      <div className="price-comparison">
        <div className="price-box current">
          <label>Current Price</label>
          <div className="price-value">
            $
            {prediction.current_price?.toLocaleString(undefined, {
              minimumFractionDigits: 2,
              maximumFractionDigits: 2,
            })}
          </div>
        </div>

        <div className="arrow-container">
          <svg width="40" height="40" viewBox="0 0 40 40" fill="none">
            <path
              d="M10 20 L30 20 M30 20 L24 14 M30 20 L24 26"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
            />
          </svg>
        </div>

        <div className="price-box predicted">
          <label>Predicted Price</label>
          <div className="price-value">
            $
            {prediction.predicted_price?.toLocaleString(undefined, {
              minimumFractionDigits: 2,
              maximumFractionDigits: 2,
            })}
          </div>
        </div>
      </div>

      <div
        className={`change-indicator ${isPositive ? "positive" : "negative"}`}
      >
        <span className="change-icon">{isPositive ? "↑" : "↓"}</span>
        <span className="change-value">
          $
          {Math.abs(priceChange).toLocaleString(undefined, {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
          })}
        </span>
        <span className="change-percent">
          ({isPositive ? "+" : ""}
          {percentChange}%)
        </span>
      </div>

      <div className="metrics-grid">
        <div className="metric">
          <label>Confidence</label>
          <div className="metric-value">
            <div className="confidence-bar">
              <div
                className="confidence-fill"
                style={{ width: `${prediction.confidence || 0}%` }}
              ></div>
            </div>
            <span>{prediction.confidence?.toFixed(1) || 0}%</span>
          </div>
        </div>

        <div className="metric">
          <label>Volatility</label>
          <div className="metric-value volatility">
            {(prediction.volatility * 100)?.toFixed(2) || 0}%
          </div>
        </div>
      </div>
    </div>
  );
};

export default ResultsCard;