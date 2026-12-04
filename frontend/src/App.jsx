import {
  BrowserRouter,
  Routes,
  Route,
  Link,
} from "react-router-dom";

import AppLayout from "./components/layout/AppLayout";

import Overview from "./pages/Overview";
import Jobs from "./pages/Jobs";
import JobDetails from "./pages/JobDetails";
import Applications from "./pages/Applications";
import ApplicationDetails from "./pages/ApplicationDetails";
import FollowUps from "./pages/FollowUps";
import Analytics from "./pages/Analytics";
import ResumesPage from "./pages/ResumesPage";
import PlaceholderPage from "./pages/PlaceholderPage";

import { navigation } from "./constants/navigation";

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route index element={<Overview />} />

          <Route path="/jobs" element={<Jobs />} />

          <Route
            path="/jobs/:jobId"
            element={<JobDetails />}
          />

          <Route
            path="/applications"
            element={<Applications />}
          />

          <Route
            path="/applications/:applicationId"
            element={<ApplicationDetails />}
          />

          <Route
            path="/follow-ups"
            element={<FollowUps />}
          />

          <Route
            path="/analytics"
            element={<Analytics />}
          />

          <Route
            path="/resumes"
            element={<ResumesPage />}
          />

          {navigation
            .filter(
              (item) =>
                ![
                  "/",
                  "/jobs",
                  "/applications",
                  "/follow-ups",
                  "/analytics",
                  "/resumes",
                ].includes(item.path)
            )
            .map((item) => (
              <Route
                key={item.path}
                path={item.path}
                element={
                  <PlaceholderPage
                    title={item.name}
                    description={item.description}
                    icon={item.icon}
                  />
                }
              />
            ))}

          <Route
            path="*"
            element={
              <section className="panel empty-state">
                <h2>Page not found</h2>

                <p>The requested page does not exist.</p>

                <Link to="/" className="text-link">
                  Return to overview
                </Link>
              </section>
            }
          />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;