import { Outlet } from "react-router-dom";

import Sidebar from "./Sidebar";
import Header from "./Header";

import "../../styles/layout.css";

export default function AppLayout() {
  return (
    <div className="app-shell">
      <a
        href="#main-content"
        className="skip-link"
        onClick={(event) => {
          event.preventDefault();

          const main = document.getElementById("main-content");

          main?.focus();
          main?.scrollIntoView();
        }}
      >
        Skip to main content
      </a>

      <Sidebar />

      <div className="main-wrapper">
        <Header />

        <main
          id="main-content"
          className="main-content"
          tabIndex={-1}
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
}