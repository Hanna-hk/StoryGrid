import { Loader2, Send } from "lucide-react";
import { useEffect, useState } from "react";
import { api, errorMessage } from "../../api";
import { useApp } from "../../context";

// Asked once per page load while connected and shared by every button; retries if disconnected or unreachable.
let statusRequest: Promise<boolean> | null = null;
const connected = () => {
  if (!statusRequest) {
    statusRequest = api
      .discordStatus()
      .then((s) => {
        if (!s.connected) statusRequest = null;
        return s.connected;
      })
      .catch(() => {
        statusRequest = null;
        return false;
      });
  }
  return statusRequest;
};

/** Sends one post (postId) or every post of a campaign (campaignId) to the Discord channel behind the server's webhook. */
export default function DiscordButton({ postId, campaignId, label, primary = false }: { postId?: number; campaignId?: number; label?: string; primary?: boolean }) {
  const { notify } = useApp();
  const [ready, setReady] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let alive = true;
    connected().then((v) => alive && setReady(v));
    return () => {
      alive = false;
    };
  }, []);

  async function send() {
    setBusy(true);
    try {
      const result = postId ? await api.sendPostToDiscord(postId) : await api.sendCampaignToDiscord(campaignId!);
      if (result.failed.length) notify("error", `Sent ${result.sent}, but ${result.failed.length} failed: ${result.failed[0].error}`);
      else notify("success", result.sent === 1 ? "Sent to Discord." : `Sent ${result.sent} posts to Discord.`);
      result.notes.slice(0, 2).forEach((n) => notify("info", n));
    } catch (err) {
      notify("error", errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <button
      type="button"
      className={primary ? "btn-primary" : "btn-secondary"}
      disabled={busy || ready === false}
      title={ready === false ? "Discord is not connected. Set DISCORD_WEBHOOK_URL in .env on the server and restart." : undefined}
      onClick={send}
    >
      {busy ? <Loader2 size={14} className="animate-spin" /> : <Send size={14} />} {label ?? "Send to Discord"}
    </button>
  );
}
