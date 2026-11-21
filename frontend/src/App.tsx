import { Link, Route, Routes } from "react-router-dom";

import Dashboard from "./pages/Dashboard";
import GroupDetail from "./pages/GroupDetail";
import History from "./pages/History";
import JobDetail from "./pages/JobDetail";
import NewGroup from "./pages/NewGroup";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Dashboard />} />
      <Route path="/groups/new" element={<NewGroup />} />
      <Route path="/groups/:id" element={<GroupDetail />} />
      <Route path="/jobs/:id" element={<JobDetail />} />
      <Route path="/history" element={<History />} />
      <Route
        path="*"
        element={
          <main>
            <h1>Not found</h1>
            <Link to="/">Back to dashboard</Link>
          </main>
        }
      />
    </Routes>
  );
}
