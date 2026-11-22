import { Link, NavLink, Route, Routes } from "react-router-dom";

import Dashboard from "./pages/Dashboard";
import GroupDetail from "./pages/GroupDetail";
import History from "./pages/History";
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
            <span className="brand__mark" aria-hidden="true">
              IP
            </span>
            InfraPilot
          </Link>
          <nav className="nav" aria-label="Main">
            <NavLink className={navClass} to="/" end>
              Groups
            </NavLink>
            <NavLink className={navClass} to="/groups/new">
              New group
            </NavLink>
            <NavLink className={navClass} to="/history">
              History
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
          <Route path="/history" element={<History />} />
          <Route
            path="*"
            element={
              <div className="page">
                <div className="empty">
                  <p className="eyebrow">404</p>
                  <h2>Page not found</h2>
                  <p className="muted">There is nothing at this address.</p>
                  <Link className="btn btn--secondary" to="/">
                    Back to groups
                  </Link>
                </div>
              </div>
            }
          />
        </Routes>
      </main>

      <footer className="appfooter">
        <div className="container">
          Runs locally. One operator, no accounts. Groups, jobs and Terraform state live on the
          <span className="mono"> data </span> volume.
        </div>
      </footer>
    </div>
  );
}
