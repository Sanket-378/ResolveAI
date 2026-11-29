import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../services/api";
import { useAuth } from "./AuthContext";

const AppContext = createContext(null);
const WELCOME_MESSAGE = "Hi! I’m ResolveAI. Tell me what’s getting in your way, and I’ll help you work through it with safe, knowledge-base-aware guidance.";
const newConversationId = () => (globalThis.crypto?.randomUUID ? globalThis.crypto.randomUUID() : `conversation-${Date.now()}`);

export function AppProvider({ children }) {
  const { user } = useAuth();
  const [health, setHealth] = useState({ state: "checking", label: "Checking backend" });
  const [knowledge, setKnowledge] = useState({ stats: null, documents: [], loading: true, error: "" });
  const [messages, setMessages] = useState([{ role: "assistant", content: WELCOME_MESSAGE }]);
  const [conversationId, setConversationId] = useState(newConversationId);
  const [isLoading, setIsLoading] = useState(false);
  const [chatError, setChatError] = useState("");
  const [ticketStats, setTicketStats] = useState({ total: 0, open: 0, in_progress: 0, critical_active: 0, resolved: 0 });
  const knowledgeRequestRef = useRef(null);
  

  const loadKnowledge = useCallback(async () => {
    if (knowledgeRequestRef.current) return knowledgeRequestRef.current;
    setKnowledge((current) => ({ ...current, loading: true, error: "" }));
    const request = (async () => {
      try {
      const [stats, documents] = await Promise.all([api.knowledgeStats(), api.knowledgeDocuments()]);
      setKnowledge({ stats, documents, loading: false, error: "" });
      } catch (error) {
        setKnowledge({ stats: null, documents: [], loading: false, error: error.message || "Knowledge base status is unavailable." });
      }
    })();
    knowledgeRequestRef.current = request;
    try { await request; } finally { if (knowledgeRequestRef.current === request) knowledgeRequestRef.current = null; }
  }, []);

  useEffect(() => {
    api.health().then(() => setHealth({ state: "online", label: "Backend connected" })).catch(() => setHealth({ state: "offline", label: "Backend unavailable" }));
    if (user) loadKnowledge();
  }, [loadKnowledge, user]);

  const loadTicketStats = useCallback(async () => {
    const stats = await api.ticketStats();
    setTicketStats(stats);
    return stats;
  }, []);

  const sendMessage = useCallback(async (draft, { retry = false } = {}) => {
    const message = draft.trim();
    if (!message || isLoading) return false;
    const historyMessages = retry ? messages.slice(0, -1) : messages;
    const history = historyMessages.slice(-12).map(({ role, content }) => ({ role, content }));
    if (!retry) setMessages((current) => [...current, { role: "user", content: message }]);
    setChatError("");
    setIsLoading(true);
    try {
      const payload = await api.agentChat({ message, conversation_id: conversationId, history });
      setMessages((current) => [...current, {
        role: "assistant", content: payload.response, sources: payload.sources || [], guidanceType: payload.grounded ? "document-grounded" : "general-guidance",
        agentActivity: payload.agent_activity || [], issueCategory: payload.issue_category, proposedPriority: payload.proposed_priority,
        targetResponseTime: payload.target_response_time, escalationAssessment: payload.escalation_assessment, ticketProposal: payload.ticket_proposal,
        confirmationStatus: payload.confirmation_status, ticket: payload.ticket,
      }]);
      return true;
    } catch (error) {
      setChatError(error.message || "ResolveAI could not answer right now.");
      return false;
    } finally { setIsLoading(false); }
  }, [conversationId, isLoading, messages]);

  const retryLastMessage = useCallback(async () => {
    const failedMessage = [...messages].reverse().find((item) => item.role === "user");
    return failedMessage ? sendMessage(failedMessage.content, { retry: true }) : false;
  }, [messages, sendMessage]);

  const newConversation = useCallback(() => {
    setMessages([{ role: "assistant", content: WELCOME_MESSAGE }]);
    setConversationId(newConversationId());
    setChatError("");
  }, []);

  const confirmProposal = useCallback(async (proposalId, action) => {
    setMessages((current) => current.map((item) => item.ticketProposal?.proposal_id === proposalId ? { ...item, confirmationStatus: action === "approve" ? "submitting" : item.confirmationStatus } : item));
    try {
      const payload = await api.confirmProposal({ conversation_id: conversationId, proposal_id: proposalId, action });
      setMessages((current) => current.map((item) => item.ticketProposal?.proposal_id === proposalId ? { ...item, confirmationStatus: payload.status, ticketProposal: payload.proposal, ticket: payload.ticket } : item));
      await loadTicketStats();
      return payload;
    } catch (error) {
      setChatError(error.message || "The proposal could not be updated.");
      setMessages((current) => current.map((item) => item.ticketProposal?.proposal_id === proposalId ? { ...item, confirmationStatus: "awaiting_confirmation" } : item));
      return null;
    }
  }, [conversationId, loadTicketStats]);

  const value = useMemo(() => ({ health, knowledge, messages, conversationId, isLoading, chatError, ticketStats, loadKnowledge, loadTicketStats, sendMessage, retryLastMessage, newConversation, confirmProposal, setChatError }), [health, knowledge, messages, conversationId, isLoading, chatError, ticketStats, loadKnowledge, loadTicketStats, sendMessage, retryLastMessage, newConversation, confirmProposal]);
  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp() { return useContext(AppContext); }
