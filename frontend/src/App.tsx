import React, { useCallback, useEffect, useState } from "react";
import { api } from "./api/client";
import { Layout, type NavTab } from "./components/Layout";
import { I18nProvider } from "./i18n";
import { FeedPage } from "./pages/FeedPage";
import { ProfilesPage } from "./pages/ProfilesPage";
import { SettingsPage } from "./pages/SettingsPage";
import { TrackerPage } from "./pages/TrackerPage";
import { ThemeProvider } from "./theme/ThemeContext";
import type { Profile } from "./types";

const AppShell: React.FC = () => {
  const [activeTab, setActiveTab] = useState<NavTab>("feed");
  const [profiles, setProfiles] = useState<Profile[]>([]);

  const loadProfiles = useCallback(async () => {
    try {
      const list = await api.listProfiles();
      setProfiles(list);
    } catch {
      // backend might still be starting up
    }
  }, []);

  useEffect(() => {
    loadProfiles();
  }, [loadProfiles]);

  const activeProfile = profiles.find((p) => p.is_active) || null;

  return (
    <Layout activeTab={activeTab} onSelectTab={setActiveTab} activeProfile={activeProfile}>
      {activeTab === "feed" && (
        <FeedPage
          activeProfile={activeProfile}
          onProfileUpdated={loadProfiles}
          onGoToProfiles={() => setActiveTab("profiles")}
        />
      )}
      {activeTab === "profiles" && <ProfilesPage profiles={profiles} onRefresh={loadProfiles} />}
      {activeTab === "tracker" && <TrackerPage />}
      {activeTab === "settings" && <SettingsPage />}
    </Layout>
  );
};

export const App: React.FC = () => (
  <ThemeProvider>
    <I18nProvider>
      <AppShell />
    </I18nProvider>
  </ThemeProvider>
);

export default App;
