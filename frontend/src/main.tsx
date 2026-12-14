import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import "./index.css";
import CallLog from "./pages/CallLog";
import CallTesting from "./pages/CallTesting";
import CustomerCall from "./pages/CustomerCall";
import HumanQueue from "./pages/HumanQueue";
import KnowledgeGaps from "./pages/KnowledgeGaps";
import Leads from "./pages/Leads";
import LiveCall from "./pages/LiveCall";
import Overview from "./pages/Overview";
import Reports from "./pages/Reports";
import SettingsPage from "./pages/Settings";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        {/* Public page for customers: share this link instead of a phone number. */}
        <Route path="/call" element={<CustomerCall />} />
        <Route element={<Layout />}>
          <Route path="/" element={<Overview />} />
          <Route path="/queue" element={<HumanQueue />} />
          <Route path="/gaps" element={<KnowledgeGaps />} />
          <Route path="/leads" element={<Leads />} />
          <Route path="/calls" element={<CallLog />} />
          <Route path="/reports" element={<Reports />} />
          <Route path="/live" element={<LiveCall />} />
          <Route path="/testing" element={<CallTesting />} />
          <Route path="/settings" element={<SettingsPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </StrictMode>,
);
