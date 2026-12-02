import {
  LayoutDashboard,
  BriefcaseBusiness,
  Kanban,
  ChartNoAxesCombined,
  CalendarCheck,
  FileText,
  Settings,
} from "lucide-react";

export const navigation = [
  {
    name: "Overview",
    path: "/",
    icon: LayoutDashboard,
    description: "Monitor your job search progress.",
  },
  {
    name: "Jobs",
    path: "/jobs",
    icon: BriefcaseBusiness,
    description: "Discover and organize job opportunities.",
  },
  {
    name: "Applications",
    path: "/applications",
    icon: Kanban,
    description: "Manage your application pipeline.",
  },
  {
    name: "Analytics",
    path: "/analytics",
    icon: ChartNoAxesCombined,
    description: "Understand your job search performance.",
  },
  {
    name: "Follow-ups",
    path: "/follow-ups",
    icon: CalendarCheck,
    description: "Stay on top of important tasks and reminders.",
  },
  {
    name: "Resumes",
    path: "/resumes",
    icon: FileText,
    description: "Manage and compare your resume versions.",
  },
  {
    name: "Settings",
    path: "/settings",
    icon: Settings,
    description: "Manage your CareerIQ preferences.",
  },
];