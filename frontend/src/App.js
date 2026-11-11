import "@/App.css";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import { AuthProvider } from "@/context/AuthContext";
import ProtectedRoute from "@/components/ProtectedRoute";
import Landing from "@/pages/Landing";
import Login from "@/pages/Login";
import Register from "@/pages/Register";
import Dashboard from "@/pages/Dashboard";
import Create from "@/pages/Create";
import Viewer from "@/pages/Viewer";
import PreviewBeforePay from "@/pages/PreviewBeforePay";
import Occasions from "@/pages/Occasions";
import Pricing from "@/pages/Pricing";
import Checkout from "@/pages/Checkout";
import PaymentSuccess from "@/pages/PaymentSuccess";
import Orders from "@/pages/Orders";
import Download from "@/pages/Download";
import PrintStorybook from "@/pages/PrintStorybook";
import About from "@/pages/About";
import Contact from "@/pages/Contact";
import Legal from "@/pages/Legal";
import Gift from "@/pages/Gift";
import Admin from "@/pages/Admin";
import AdminLogin from "@/pages/AdminLogin";
import { useAuth } from "@/context/AuthContext";

const guard = (el) => <ProtectedRoute>{el}</ProtectedRoute>;

function isAdminUser(user) {
    if (!user) return false;
    const role = String(user.role || "").toLowerCase();
    return role === "admin" || Boolean(user.is_admin || user.isAdmin || user.admin);
}

function AdminRoute({ children }) {
    const { user, ready } = useAuth();
    if (!ready) return null;
    if (!user) return <Navigate to="/admin/login" replace />;
    if (!isAdminUser(user)) return <Navigate to="/dashboard" replace />;
    return children;
}

function App() {
    return (
        <div className="App grain">
            <AuthProvider>
                <BrowserRouter>
                    <Routes>
                        <Route path="/" element={<Landing />} />
                        <Route path="/login" element={<Login />} />
                        <Route path="/register" element={<Register />} />
                        <Route path="/occasions" element={<Occasions />} />
                        <Route path="/pricing" element={<Pricing />} />
                        <Route path="/about" element={<About />} />
                        <Route path="/contact" element={<Contact />} />
                        <Route path="/privacy" element={<Legal slug="privacy" />} />
                        <Route path="/terms" element={<Legal slug="terms" />} />
                        <Route path="/refund-policy" element={<Legal slug="refund-policy" />} />
                        <Route path="/copyright" element={<Legal slug="copyright" />} />
                        <Route path="/ai-disclosure" element={<Legal slug="ai-disclosure" />} />
                        <Route path="/cookie-policy" element={<Legal slug="cookie-policy" />} />
                        <Route path="/photo-policy" element={<Legal slug="photo-policy" />} />
                        <Route path="/gift/:token" element={<Gift />} />

                        <Route path="/dashboard" element={guard(<Dashboard />)} />
                        <Route path="/create" element={guard(<Create />)} />
                        <Route path="/preview/:id" element={guard(<PreviewBeforePay />)} />
                        <Route path="/book/:id" element={guard(<Viewer />)} />
                        <Route path="/checkout/:id" element={guard(<Checkout />)} />
                        <Route path="/payment/success" element={guard(<PaymentSuccess />)} />
                        <Route path="/orders" element={guard(<Orders />)} />
                        <Route path="/download/:id" element={guard(<Download />)} />
                        <Route path="/keepsake/:id" element={guard(<Download />)} />
                        <Route path="/print/:id" element={guard(<PrintStorybook />)} />
                        <Route path="/admin/login" element={<AdminLogin />} />
                        <Route path="/admin" element={<AdminRoute><Admin /></AdminRoute>} />
                        <Route path="*" element={<Navigate to="/" replace />} />
                    </Routes>
                </BrowserRouter>
                <Toaster position="top-center" richColors />
            </AuthProvider>
        </div>
    );
}

export default App;
