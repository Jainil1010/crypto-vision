import bcrypt from 'bcryptjs';
import jwt from 'jsonwebtoken';
import { getDB } from '../config/database.js';
import { JWT_SECRET, JWT_EXPIRE } from '../config/env.js';
import { createAccount } from '../config/blockchain.js';
import Web3 from 'web3';
import {WALLET_ADDRESS_2, WALLET_ADDRESS_3, WALLET_ADDRESS_4, WALLET_PRIVATE_KEY_2, WALLET_PRIVATE_KEY_3, WALLET_PRIVATE_KEY_4} from '../config/env.js'

// Initialize Web3
const web3 = new Web3(process.env.GANACHE_URL || 'http://127.0.0.1:7545');

// Pool of Ganache accounts (from your Ganache setup)
// You need to manually copy these from Ganache GUI
const GANACHE_ACCOUNTS = [
  {
    address: WALLET_ADDRESS_2, // Account Index 2 (user 1)
    privateKey: WALLET_PRIVATE_KEY_2 // Get from Ganache GUI
  },
  {
    address: WALLET_ADDRESS_3, // Account Index 3 (user 2)
    privateKey: WALLET_PRIVATE_KEY_3
  },
  {
    address: WALLET_ADDRESS_4, // Account Index 4 (user 3)
    privateKey: WALLET_PRIVATE_KEY_4
  },
  // Add more as needed
];

let accountIndex = 0;

// Get next available Ganache account
const getNextGanacheAccount = async () => {
  const db = getDB();

  // Get all wallet addresses already assigned to users
  const [usedWallets] = await db.execute(
    'SELECT wallet_address FROM users WHERE wallet_address IS NOT NULL'
  );

  const usedAddresses = usedWallets.map(row => row.wallet_address.toLowerCase());

  // Find first available account not in database
  for (let i = 0; i < GANACHE_ACCOUNTS.length; i++) {
    const account = GANACHE_ACCOUNTS[i];
    
    if (!usedAddresses.includes(account.address.toLowerCase())) {
      console.log(`✅ Assigning Ganache Account #${i + 2}: ${account.address}`);
      return account;
    }
  }

  throw new Error('❌ No more Ganache accounts available - all are assigned to users');
};


// Register new user
export const register = async (req, res) => {
    try {
        const { name, email, password } = req.body;

        // Validation
        if (!name || !email || !password) {
            return res.status(400).json({
                success: false,
                message: 'Please provide name, email, and password'
            });
        }

        if (password.length < 6) {
            return res.status(400).json({
                success: false,
                message: 'Password must be at least 6 characters long'
            });
        }

        const db = getDB();

        // Check if user already exists
        const [existingUser] = await db.execute(
            'SELECT id FROM users WHERE email = ?',
            [email]
        );

        if (existingUser.length > 0) {
            return res.status(400).json({
                success: false,
                message: 'User with this email already exists'
            });
        }

        // Hash password
        const saltRounds = 12;
        const hashedPassword = await bcrypt.hash(password, saltRounds);

        // ✅ Get a REAL Ganache account (not random)
        const ganacheAccount = await getNextGanacheAccount();
        
        if (!ganacheAccount) {
            return res.status(500).json({
                success: false,
                message: 'Failed to assign blockchain wallet'
            });
        }

        console.log(`✅ Assigned wallet ${ganacheAccount.address} to user ${email}`);

        // Insert user into database
        const [result] = await db.execute(
            'INSERT INTO users (name, email, password, wallet_address, private_key) VALUES (?, ?, ?, ?, ?)',
            [name, email, hashedPassword, ganacheAccount.address, ganacheAccount.privateKey]
        );

        // Generate JWT token
        const token = jwt.sign(
            { 
                id: result.insertId, 
                email: email,
                wallet_address: ganacheAccount.address
            },
            JWT_SECRET,
            { expiresIn: JWT_EXPIRE }
        );

        res.status(201).json({
            success: true,
            message: 'User registered successfully',
            data: {
                token,
                user: {
                    id: result.insertId,
                    name,
                    email,
                    wallet_address: ganacheAccount.address
                    // ❌ Never return private key to frontend!
                }
            }
        });

    } catch (error) {
        console.error('Registration error:', error);
        res.status(500).json({
            success: false,
            message: 'Internal server error'
        });
    }
};

// Login user
export const login = async (req, res) => {
    try {
        const { email, password } = req.body;

        // Validation
        if (!email || !password) {
            return res.status(400).json({
                success: false,
                message: 'Please provide email and password'
            });
        }

        const db = getDB();

        // Find user by email
        const [users] = await db.execute(
            'SELECT id, name, email, password, wallet_address FROM users WHERE email = ?',
            [email]
        );

        if (users.length === 0) {
            return res.status(401).json({
                success: false,
                message: 'Invalid email or password'
            });
        }

        const user = users[0];

        // Check password
        const isPasswordValid = await bcrypt.compare(password, user.password);

        if (!isPasswordValid) {
            return res.status(401).json({
                success: false,
                message: 'Invalid email or password'
            });
        }

        // Generate JWT token
        const token = jwt.sign(
            { 
                id: user.id, 
                email: user.email,
                wallet_address: user.wallet_address
            },
            JWT_SECRET,
            { expiresIn: JWT_EXPIRE }
        );

        res.status(200).json({
            success: true,
            message: 'Login successful',
            data: {
                token,
                user: {
                    id: user.id,
                    name: user.name,
                    email: user.email,
                    wallet_address: user.wallet_address
                }
            }
        });

    } catch (error) {
        console.error('Login error:', error);
        res.status(500).json({
            success: false,
            message: 'Internal server error'
        });
    }
};

// Get user profile
export const getProfile = async (req, res) => {
    try {
        const userId = req.user.id;
        const db = getDB();

        const [users] = await db.execute(
            'SELECT id, name, email, wallet_address, created_at FROM users WHERE id = ?',
            [userId]
        );

        if (users.length === 0) {
            return res.status(404).json({
                success: false,
                message: 'User not found'
            });
        }

        const user = users[0];

        res.status(200).json({
            success: true,
            data: {
                user: {
                    id: user.id,
                    name: user.name,
                    email: user.email,
                    wallet_address: user.wallet_address,
                    created_at: user.created_at
                }
            }
        });

    } catch (error) {
        console.error('Get profile error:', error);
        res.status(500).json({
            success: false,
            message: 'Internal server error'
        });
    }
};

// Update user profile
export const updateProfile = async (req, res) => {
    try {
        const userId = req.user.id;
        const { name } = req.body;

        if (!name) {
            return res.status(400).json({
                success: false,
                message: 'Name is required'
            });
        }

        const db = getDB();

        await db.execute(
            'UPDATE users SET name = ? WHERE id = ?',
            [name, userId]
        );

        res.status(200).json({
            success: true,
            message: 'Profile updated successfully'
        });

    } catch (error) {
        console.error('Update profile error:', error);
        res.status(500).json({
            success: false,
            message: 'Internal server error'
        });
    }
};

export const logout = (req, res) => {
  try {
    const token = req.header('Authorization')?.replace('Bearer ', '');
    
    if (token) {
      tokenBlacklist.add(token);
    }

    res.json({ message: 'Logout successful' });
  } catch (error) {
    console.error('Logout error:', error);
    res.status(500).json({ message: 'Server error' });
  }
};