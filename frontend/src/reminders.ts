import { useEffect, useState } from "react";
import { api } from "./api";
import { PLATFORM } from "./components/campaign/shared";

const SEEN_KEY = "hub-reminded";
const CHECK_EVERY_MS = 60_000;
const LEAD_MINUTES = 10;

/**
 * Step 7: checks every minute for posts due within the next 10 minutes (or overdue and not marked posted).
 * Each post triggers one in-app toast + one browser notification. Returns the number of due posts for the sidebar badge.
 */
export function useReminders(notify: (kind: "info", message: string) => void): number {
  const [due, setDue] = useState(0);
  useEffect(() => {
    let alive = true;
    async function check() {
      try {
        const posts = await api.reminders(LEAD_MINUTES);
        if (!alive) return;
        setDue(posts.length);
        const seen = new Set<number>(JSON.parse(localStorage.getItem(SEEN_KEY) || "[]"));
        for (const post of posts) {
          if (seen.has(post.id)) continue;
          seen.add(post.id);
          const message = `Time to post on ${PLATFORM[post.channel].label}: “${post.idea_title}” (${post.scheduled_at?.slice(11, 16)})`;
          notify("info", message);
          if (typeof Notification !== "undefined" && Notification.permission === "granted") {
            const n = new Notification("StoryGrid reminder", { body: message, icon: post.image_url ?? undefined, tag: `post-${post.id}` });
            n.onclick = () => { window.focus(); window.location.assign("/calendar"); };
          }
        }
        localStorage.setItem(SEEN_KEY, JSON.stringify([...seen].slice(-500)));
      } catch {
        /* backend offline: try again next minute */
      }
    }
    check();
    const timer = window.setInterval(check, CHECK_EVERY_MS);
    return () => { alive = false; window.clearInterval(timer); };
  }, [notify]);
  return due;
}
