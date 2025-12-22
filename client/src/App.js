import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { Toaster } from 'react-hot-toast';

// Components
import Navbar from './components//Navbar';
import Footer from './components//Footer';

// Pages
import Home from './pages/Home/Home';
import Login from './pages/Auth/Login';
import Register from './pages/Auth/Register';
import Dashboard from './pages/Dashboard/Dashboard.js';
import Trading from './pages/Trading/Trading.js';
import Portfolio from './pages/Portfolio/Portfolio.js';
import Profile from './pages/Profile/Profile.js';
import Predictions from './pages/Predictions/Predictions';

// Context
import { AuthProvider } from './context/AuthContext.js';

function App() {
  return (
    <AuthProvider>
      <Router>
        <div className="App">
          <Navbar />
          <main className="main-content">
            <Routes>
              <Route path="/" element={<Home />} />
              <Route path="/login" element={<Login />} />
              <Route path="/register" element={<Register />} />
              <Route path="dashboard" element={<Dashboard />} />
              <Route path="trading" element={<Trading />} />
              <Route path="portfolio" element={<Portfolio />} />
              <Route path="profile" element={<Profile />} />
              <Route path="/predictions" element={<Predictions />} />
            </Routes>
          </main>
          <Footer />
          <Toaster 
            position="top-right"
            toastOptions={{
              duration: 4000,
              style: {
                background: 'rgba(26, 26, 46, 0.9)',
                color: '#fff',
                border: '1px solid #334155',
                backdropFilter: 'blur(10px)',
              },
            }}
          />
        </div>
      </Router>
    </AuthProvider>
  );
}

export default App;