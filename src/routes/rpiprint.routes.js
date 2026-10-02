const express = require('express');
const router = express.Router();
const { createBookOrder } = require('../controllers/rpiprint.createOrder');

// POST /api/rpiprint/create-order
router.post('/create-order', createBookOrder);

module.exports = router;
