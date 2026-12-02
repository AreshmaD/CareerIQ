import { NavLink } from "react-router-dom";
import { ChartNoAxesCombined } from "lucide-react";

import { navigation } from "../../constants/navigation";

export default function Sidebar() {
  return (
    <aside className="sidebar">
      <NavLink to="/" className="brand">
        <div className="brand-icon">
          <ChartNoAxesCombined size={22} />
        </div>

        <div className="brand-text">
          <span className="brand-name">CareerIQ</span>
          <span className="brand-caption">
            Career Intelligence
          </span>
        </div>
      </NavLink>

      <div className="nav-label">WORKSPACE</div>

      <nav className="sidebar-nav" aria-label="Main navigation">
        {navigation.map(({ name, path, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === "/"}
            className={({ isActive }) =>
              `nav-item ${isActive ? "active" : ""}`
            }
          >
            <Icon size={19} strokeWidth={1.8} />
            <span>{name}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sidebar-footer">
        <div className="workspace-indicator" />
        <div>
          <strong>Local workspace</strong>
          <span>CareerIQ MVP</span>
        </div>
      </div>
    </aside>
  );
}