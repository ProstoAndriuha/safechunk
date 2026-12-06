// Example: Sending long Markdown replies in a discord.js bot (2000-char limit).
import { sendDiscordChunks } from "safechunk/adapters";

export async function sendLongReply(
  channel: { send: (content: string) => Promise<unknown> },
  markdownText: string,
): Promise<void> {
  await sendDiscordChunks((part) => channel.send(part), markdownText, {
    format: "markdown",
  });
}
