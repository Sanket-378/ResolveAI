import { HashRouter, Route, Routes } from "react-router-dom";
import { AppProvider } from "./context/AppContext";
import AppLayout from "./components/layout/AppLayout";
import AssistantPage from "./pages/AssistantPage";
import TicketsPage from "./pages/TicketsPage";
import TicketDetailsPage from "./pages/TicketDetailsPage";
import KnowledgeBasePage from "./pages/KnowledgeBasePage";
import NotFoundPage from "./pages/NotFoundPage";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import UnauthorizedPage from "./pages/UnauthorizedPage";
import AdminUsersPage from "./pages/AdminUsersPage";
import ProtectedRoute from "./components/auth/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import "./App.css";

export default function App() { return <HashRouter><AuthProvider><AppProvider><Routes><Route path="/login" element={<LoginPage />} /><Route path="/register" element={<RegisterPage />} /><Route path="/unauthorized" element={<UnauthorizedPage />} /><Route element={<ProtectedRoute><AppLayout /></ProtectedRoute>}><Route path="/" element={<AssistantPage />} /><Route path="/tickets" element={<TicketsPage />} /><Route path="/tickets/:ticketId" element={<TicketDetailsPage />} /><Route path="/knowledge-base" element={<KnowledgeBasePage />} /><Route path="/admin/users" element={<AdminUsersPage />} /><Route path="*" element={<NotFoundPage />} /></Route></Routes></AppProvider></AuthProvider></HashRouter>; }
