import express from 'express';
import { predictPrice } from '../controllers/prediction.controller.js';
import { authenticateToken } from '../middlewares/auth.middleware.js';

const predictionRoutes = express.Router();

predictionRoutes.get('/:symbol/:timeframe', authenticateToken, predictPrice)

export default predictionRoutes;