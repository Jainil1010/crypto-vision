import React from "react";

// Crypto Icons Component
const CryptoIcon = ({ symbol, label, isActive, onClick }) => (
  <button
    className={`crypto-icon ${isActive ? "active" : ""}`}
    onClick={() => onClick(symbol)}
    aria-label={label}
  >
    <span className="crypto-symbol">{symbol}</span>
    <span className="crypto-label">{label}</span>
  </button>
);

export default CryptoIcon;