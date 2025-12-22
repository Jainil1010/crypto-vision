import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import {
  User,
  Mail,
  Wallet,
  Copy,
  Edit2,
  Save,
  X,
  LogOut,
  Shield,
  Calendar,
  CheckCircle,
  AlertCircle,
  Eye,
  EyeOff
} from 'lucide-react';
import axios from 'axios';
import { useAuth } from '../../context/AuthContext';
import { useNavigate } from 'react-router-dom';
import { toast } from 'react-toastify';
import './Profile.css';

const Profile = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [showWallet, setShowWallet] = useState(false);
  const [formData, setFormData] = useState({
    name: '',
    email: ''
  });
  const [profileData, setProfileData] = useState(null);
  const [copied, setCopied] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    fetchProfileData();
  }, []);

  const fetchProfileData = async () => {
    try {
      setLoading(true);
      const response = await axios.get('/api/v1/auth/profile');
      setProfileData(response.data.data.user);
      setFormData({
        name: response.data.data.user.name,
        email: response.data.data.user.email
      });
      setLoading(false);
    } catch (error) {
      console.error('Error fetching profile:', error);
      toast.error('Failed to load profile');
      setLoading(false);
    }
  };

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
  };

  const handleUpdateProfile = async () => {
    try {
      setSaving(true);
      const response = await axios.put('/api/v1/auth/profile', {
        name: formData.name
      });
      
      if (response.data.success) {
        setProfileData(prev => ({
          ...prev,
          name: formData.name
        }));
        setEditing(false);
        toast.success('Profile updated successfully!');
      }
      setSaving(false);
    } catch (error) {
      console.error('Error updating profile:', error);
      toast.error(error.response?.data?.message || 'Failed to update profile');
      setSaving(false);
    }
  };

  const handleCancel = () => {
    setFormData({
      name: profileData.name,
      email: profileData.email
    });
    setEditing(false);
  };

  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    toast.success('Copied to clipboard!');
    setTimeout(() => setCopied(false), 2000);
  };

  const handleLogout = () => {
    logout();
    toast.success('Logged out successfully!');
    navigate('/');
  };

  if (loading) {
    return (
      <div className="profile-loading">
        <div className="spinner"></div>
        <p>Loading profile...</p>
      </div>
    );
  }

  return (
    <div className="profile-container">
      {/* Header */}
      <motion.div
        className="profile-header"
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
      >
        <div className="header-content">
          <h1>My Profile</h1>
          <p>Manage your account settings and wallet information</p>
        </div>
      </motion.div>

      {/* Main Content */}
      <div className="profile-content">
        {/* User Information Card */}
        <motion.div
          className="profile-card user-info-card"
          initial={{ opacity: 0, x: -20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.1 }}
        >
          <div className="card-header">
            <div className="header-title">
              <User className="header-icon" />
              <h2>Account Information</h2>
            </div>
            {!editing && (
              <button
                className="edit-btn"
                onClick={() => setEditing(true)}
              >
                <Edit2 size={18} />
                Edit
              </button>
            )}
          </div>

          {editing ? (
            <div className="edit-form">
              <div className="form-group">
                <label>Full Name</label>
                <input
                  type="text"
                  name="name"
                  value={formData.name}
                  onChange={handleInputChange}
                  placeholder="Enter your name"
                />
              </div>

              <div className="form-group">
                <label>Email (Read-only)</label>
                <input
                  type="email"
                  name="email"
                  value={formData.email}
                  disabled
                  className="disabled-input"
                />
              </div>

              <div className="form-actions">
                <button
                  className="save-btn"
                  onClick={handleUpdateProfile}
                  disabled={saving}
                >
                  {saving ? (
                    <>
                      <div className="btn-spinner"></div>
                      Saving...
                    </>
                  ) : (
                    <>
                      <Save size={18} />
                      Save Changes
                    </>
                  )}
                </button>
                <button className="cancel-btn" onClick={handleCancel}>
                  <X size={18} />
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <div className="info-grid">
              <div className="info-item">
                <div className="info-label">
                  <User size={16} />
                  Full Name
                </div>
                <div className="info-value">{profileData?.name}</div>
              </div>

              <div className="info-item">
                <div className="info-label">
                  <Mail size={16} />
                  Email Address
                </div>
                <div className="info-value">{profileData?.email}</div>
              </div>

              <div className="info-item">
                <div className="info-label">
                  <Calendar size={16} />
                  Member Since
                </div>
                <div className="info-value">
                  {new Date(profileData?.created_at).toLocaleDateString('en-US', {
                    year: 'numeric',
                    month: 'long',
                    day: 'numeric'
                  })}
                </div>
              </div>

              <div className="info-item">
                <div className="info-label">
                  <Shield size={16} />
                  Account Status
                </div>
                <div className="info-value status-active">
                  <CheckCircle size={14} />
                  Active
                </div>
              </div>
            </div>
          )}
        </motion.div>

        {/* Wallet Information Card */}
        <motion.div
          className="profile-card wallet-info-card"
          initial={{ opacity: 0, x: 20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.2 }}
        >
          <div className="card-header">
            <div className="header-title">
              <Wallet className="header-icon wallet" />
              <h2>Wallet Information</h2>
            </div>
            <button
              className="toggle-visibility-btn"
              onClick={() => setShowWallet(!showWallet)}
            >
              {showWallet ? <EyeOff size={18} /> : <Eye size={18} />}
            </button>
          </div>

          <div className="wallet-info">
            <div className="wallet-item">
              <div className="wallet-label">
                <Wallet size={16} />
                Wallet Address
              </div>
              <div className="wallet-address-container">
                {showWallet ? (
                  <div className="wallet-address">
                    {profileData?.wallet_address}
                  </div>
                ) : (
                  <div className="wallet-address masked">
                    {profileData?.wallet_address?.substring(0, 6)}...
                    {profileData?.wallet_address?.substring(
                      profileData?.wallet_address?.length - 6
                    )}
                  </div>
                )}
                <button
                  className="copy-btn"
                  onClick={() => copyToClipboard(profileData?.wallet_address)}
                  title="Copy address"
                >
                  <Copy size={18} />
                  {copied ? 'Copied!' : 'Copy'}
                </button>
              </div>
            </div>

            <div className="wallet-notice">
              <AlertCircle size={16} />
              <div className="notice-content">
                <p className="notice-title">Blockchain Address</p>
                <p className="notice-text">
                  This is your unique blockchain wallet address. Use this address to receive cryptocurrency transfers.
                </p>
              </div>
            </div>

            <div className="wallet-actions">
              <button className="view-explorer-btn">
                <Wallet size={16} />
                View on Block Explorer
              </button>
            </div>
          </div>
        </motion.div>
      </div>

      {/* Security & Preferences Section */}
      <motion.div
        className="profile-card security-card"
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.3 }}
      >
        <div className="card-header">
          <div className="header-title">
            <Shield className="header-icon security" />
            <h2>Security & Settings</h2>
          </div>
        </div>

        <div className="security-options">
          <div className="security-item">
            <div className="security-info">
              <h3>Two-Factor Authentication</h3>
              <p>Add an extra layer of security to your account</p>
            </div>
            <button className="action-btn disabled" disabled>
              Coming Soon
            </button>
          </div>

          <div className="security-item">
            <div className="security-info">
              <h3>Login Activity</h3>
              <p>View recent login attempts and sessions</p>
            </div>
            <button className="action-btn disabled" disabled>
              Coming Soon
            </button>
          </div>

          <div className="security-item">
            <div className="security-info">
              <h3>Change Password</h3>
              <p>Update your password regularly for security</p>
            </div>
            <button className="action-btn disabled" disabled>
              Coming Soon
            </button>
          </div>
        </div>
      </motion.div>

      {/* API & Integration Section */}
      <motion.div
        className="profile-card integration-card"
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.4 }}
      >
        <div className="card-header">
          <div className="header-title">
            <Shield className="header-icon integration" />
            <h2>API & Integrations</h2>
          </div>
        </div>

        <div className="integration-info">
          <p>Manage API keys and third-party integrations for your account.</p>
          <button className="manage-api-btn disabled" disabled>
            Coming Soon
          </button>
        </div>
      </motion.div>

      {/* Danger Zone */}
      <motion.div
        className="profile-card danger-card"
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.5 }}
      >
        <div className="card-header">
          <h2>Danger Zone</h2>
        </div>

        <div className="danger-actions">
          <div className="danger-item">
            <div className="danger-info">
              <h3>Logout</h3>
              <p>Sign out of your account on this device</p>
            </div>
            <button className="logout-btn" onClick={handleLogout}>
              <LogOut size={18} />
              Logout
            </button>
          </div>

          <div className="danger-item">
            <div className="danger-info">
              <h3>Delete Account</h3>
              <p>Permanently delete your account and data</p>
            </div>
            <button className="delete-btn" disabled>
              Coming Soon
            </button>
          </div>
        </div>
      </motion.div>
    </div>
  );
};

export default Profile;