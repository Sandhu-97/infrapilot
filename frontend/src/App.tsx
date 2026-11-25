import { Link, NavLink, Route, Routes } from "react-router-dom";

import Dashboard from "./pages/Dashboard";
import GroupDetail from "./pages/GroupDetail";
import JobDetail from "./pages/JobDetail";
import NewGroup from "./pages/NewGroup";

function navClass({ isActive }: { isActive: boolean }): string {
  return isActive ? "nav__link nav__link--active" : "nav__link";
}

export default function App() {
  return (
    <div className="app">
      <header className="appbar">
        <div className="container appbar__inner">
          <Link className="brand" to="/">
            InfraPilot
          </Link>
          <nav className="nav">
            <NavLink className={navClass} to="/" end>
              Groups
            </NavLink>
            <NavLink className={navClass} to="/groups/new">
              New group
            </NavLink>
          </nav>
        </div>
      </header>

      <main className="container appmain">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/groups/new" element={<NewGroup />} />
          <Route path="/groups/:id" element={<GroupDetail />} />
          <Route path="/jobs/:id" element={<JobDetail />} />
        </Routes>
      </main>
    </div>
  );
}
