import { useLocation } from "react-router-dom";
import { ChevronRight, CircleUserRound } from "lucide-react";

import { navigation } from "../../constants/navigation";

export default function Header() {
  const { pathname } = useLocation();

  const currentPage = navigation.find(
  (item) =>
    item.path === pathname ||
    (
      item.path !== "/" &&
      pathname.startsWith(`${item.path}/`)
    )
  );

  const today = new Intl.DateTimeFormat("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  }).format(new Date());

  return (
    <header className="topbar">
      <div className="breadcrumb">
        <span>Workspace</span>

        <ChevronRight size={15} aria-hidden="true" />

        <strong>{currentPage?.name || "Page"}</strong>
      </div>

      <div className="header-right">
        <span className="header-date">{today}</span>

        <div className="profile-avatar" title="Personal workspace">
          <CircleUserRound size={23} />
        </div>
      </div>
    </header>
  );
}