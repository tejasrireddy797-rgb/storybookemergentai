const axios = require('axios');

const RPI_PRINT_API_KEY = process.env.RPI_PRINT_API_KEY;
const RPI_PRINT_BASE_URL = process.env.RPI_PRINT_BASE_URL || 'https://api.rpiprint.com';

const client = axios.create({
  baseURL: RPI_PRINT_BASE_URL,
  headers: {
    Authorization: `Bearer ${RPI_PRINT_API_KEY}`,
    'Content-Type': 'application/json',
  },
});

/**
 * Create an order with RPi Print API
 * @param {Object} orderData - Order details (product_type, pages, shipping_address, etc.)
 * @returns {Promise<Object>} Order response from RPi Print
 */
async function createOrder(orderData) {
  try {
    const response = await client.post('/orders', orderData);
    return response.data;
  } catch (error) {
    throw new Error(`RPi Print API Error: ${error.response?.data?.message || error.message}`);
  }
}

/**
 * Get order status
 * @param {string} orderId - RPi Print order ID
 * @returns {Promise<Object>} Order status details
 */
async function getOrderStatus(orderId) {
  try {
    const response = await client.get(`/orders/${encodeURIComponent(orderId)}`);
    return response.data;
  } catch (error) {
    throw new Error(`Failed to fetch order: ${error.message}`);
  }
}

/**
 * Cancel an order
 * @param {string} orderId - RPi Print order ID
 * @returns {Promise<Object>} Cancellation response
 */
async function cancelOrder(orderId) {
  try {
    const response = await client.post(`/orders/${encodeURIComponent(orderId)}/cancel`);
    return response.data;
  } catch (error) {
    throw new Error(`Failed to cancel order: ${error.message}`);
  }
}

module.exports = {
  client,
  createOrder,
  getOrderStatus,
  cancelOrder,
};
