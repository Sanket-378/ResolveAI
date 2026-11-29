import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppProvider } from "./context/AppContext";
import AppLayout from "./components/layout/AppLayout";
import AssistantPage from "./pages/AssistantPage";
import TicketsPage from "./pages/TicketsPage";
import TicketDetailsPage from "./pages/TicketDetailsPage";
import KnowledgeBasePage from "./pages/KnowledgeBasePage";
import NotFoundPage from "./pages/NotFoundPage";
import "./App.css";

export default function App() { return <BrowserRouter><AppProvider><Routes><Route element={<AppLayout />}><Route path="/" element={<AssistantPage />} /><Route path="/tickets" element={<TicketsPage />} /><Route path="/tickets/:ticketId" element={<TicketDetailsPage />} /><Route path="/knowledge-base" element={<KnowledgeBasePage />} /><Route path="*" element={<NotFoundPage />} /></Route></Routes></AppProvider></BrowserRouter>; }
