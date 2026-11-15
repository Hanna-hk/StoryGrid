import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Dashboard from "./pages/Dashboard";
import Editions from "./pages/Editions";
import MediaLibrary from "./pages/MediaLibrary";
import Settings from "./pages/Settings";
import Workspace from "./pages/Workspace";
import Campaign from "./pages/Campaign";
import PostingCalendar from "./pages/PostingCalendar";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="editions" element={<Editions />} />
        <Route path="editions/:id" element={<Workspace />} />
        <Route path="editions/:id/campaign" element={<Campaign />} />
        <Route path="calendar" element={<PostingCalendar />} />
        <Route path="media" element={<MediaLibrary />} />
        <Route path="settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
