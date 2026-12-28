import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import Notifications from "./pages/Notifications";
import Inventory from "./pages/Inventory";
import Recalls from "./pages/Recalls";
import PatientsLabs from "./pages/Patients";
import Surveillance from "./pages/Surveillance";
import Admin from "./pages/Admin";
import { can } from "./access";

export default function App() {
  const { user, ready } = useAuth();
  if (!ready) return <p className="auth muted">Loading…</p>;

  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/notifications" element={<Notifications />} />
        {can.inventory(user) && <Route path="/inventory" element={<Inventory />} />}
        <Route path="/safety" element={<Recalls />} />
        {(can.patients(user) || can.billing(user)) && <Route path="/patients" element={<PatientsLabs />} />}
        {can.surveillance(user) && <Route path="/surveillance" element={<Surveillance />} />}
        {can.administration(user) && <Route path="/admin" element={<Admin />} />}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
