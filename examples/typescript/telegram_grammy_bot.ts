// Example: Sending long HTML replies in a grammY or Telegraf Telegram bot.
import { sendTelegramChunks } from "safechunk/adapters";

export async function replyLongHtml(
  ctx: { reply: (text: string, opts?: { parse_mode?: "HTML" }) => Promise<unknown> },
  htmlReport: string,
): Promise<void> {
  await sendTelegramChunks((part) => ctx.reply(part, { parse_mode: "HTML" }), htmlReport, {
    format: "html",
  });
}
