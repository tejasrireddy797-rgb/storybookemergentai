import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import AdminLogin from './components/AdminLogin';
import AdminDashboard from './components/AdminDashboard';
import BookManagement from './components/BookManagement';
import CheckoutPage from './components/CheckoutPage';

const App = () => {
  const [adminToken, setAdminToken] = useState(() => {
    return localStorage.getItem('adminToken') || null;
  });

  const handleLogout = () => {
    setAdminToken(null);
  };

  const handleLoginSuccess = (token) => {
    setAdminToken(token);
  };

  return (
    <Router>
      <Routes>
        {/* Public Routes */}
        <Route path="/" element={<CheckoutPage />} />
        
        {/* Admin Routes */}
        <Route
          path="/admin/login"
          element={adminToken ? <Navigate to="/admin/dashboard" /> : <AdminLogin onLoginSuccess={handleLoginSuccess} />}
        />
        <Route
          path="/admin/dashboard"
          element={adminToken ? <AdminDashboard token={adminToken} onLogout={handleLogout} /> : <Navigate to="/admin/login" />}
        />
        <Route
          path="/admin/books"
          element={adminToken ? <BookManagement token={adminToken} /> : <Navigate to="/admin/login" />}
        />
      </Routes>
    </Router>
  );
};

export default App;
