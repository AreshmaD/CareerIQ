import { Outlet } from "react-router-dom";

import Sidebar from "./Sidebar";
import Header from "./Header";

import "../../styles/layout.css";

export default function AppLayout() {
  return (
    <div className="app-shell">
      <Sidebar />

      <div className="main-wrapper">
        <Header />

        <main className="main-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}