import { Info, MessageSquare, ShieldCheck } from "lucide-react";

import { AqiCategoryChip } from "../../components/AqiCategoryChip";
import type { ChatRecommendation, ChatResponse } from "../../lib/api";
import { formatHoursOld, formatIstTimeWithZone } from "../../lib/datetime";

export const SUGGESTED_QUESTIONS: readonly string[] = [
  "Can my child play outside at 5 pm?",
  "Should I open the windows now?",
  "Is a morning walk okay today?",
  "Which mask should I use?",
];

export interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  userText?: string;
  reply?: ChatResponse;
  historyText?: string;
  historyGeneratedBy?: "user" | "gemini" | "groq" | "template";
}

function sourceFooterText(source: string): string {
  if (source === "gemini") return "Worded by Gemini";
  if (source === "groq") return "Worded by Groq";
  return "Standard advice";
}

export function AskEmptyState({
  disabled,
  onSelectQuestion,
}: {
  disabled: boolean;
  onSelectQuestion: (question: string) => void;
}) {
  return (
    <section className="purvai-card space-y-4 p-6">
      <div className="flex items-start gap-3">
        <MessageSquare size={20} className="mt-0.5 shrink-0 text-primary" aria-hidden />
        <div className="space-y-1">
          <h2 className="text-lg font-semibold">Ask about the air today</h2>
          <p className="text-sm text-text-2">
            Choose a common question below or type your own (up to 500 characters).
          </p>
        </div>
      </div>

      <div className="flex flex-wrap gap-2.5">
        {SUGGESTED_QUESTIONS.map((question) => (
          <button
            key={question}
            type="button"
            disabled={disabled}
            onClick={() => onSelectQuestion(question)}
            className="purvai-btn purvai-btn-secondary h-auto py-2 text-left"
          >
            {question}
          </button>
        ))}
      </div>
    </section>
  );
}

function ReplyDataChips({ reply }: { reply: ChatResponse }) {
  const showAqiChip = reply.data_cited.includes("aqi") || reply.data_cited.includes("category");
  const observedLabel = formatIstTimeWithZone(reply.observed_at);

  return (
    <div className="flex flex-wrap items-center gap-2">
      {showAqiChip && (
        <div className="inline-flex items-center gap-2 rounded-full border border-border bg-subtle px-2.5 py-1 text-xs font-medium text-text">
          <span className="tabular-data">AQI {reply.aqi}</span>
          <AqiCategoryChip category={reply.category} />
        </div>
      )}
      {reply.data_cited.includes("source") && (
        <span className="rounded-full border border-border bg-subtle px-2.5 py-1 text-xs font-medium text-text-2">
          {reply.source_label === "Modelled" ? "Modelled estimate" : reply.source_label}
        </span>
      )}
      <span className="tabular-data rounded-full border border-border bg-subtle px-2.5 py-1 text-xs font-medium text-text-2">
        {observedLabel}
      </span>
      {reply.stale && (
        <span className="rounded-full border border-warning bg-warning-tint px-2.5 py-1 text-xs font-medium text-warning">
          {formatHoursOld(reply.age_minutes)} old
        </span>
      )}
      {reply.data_cited.includes("grap") && reply.grap_stage && (
        <span className="rounded-full border border-border bg-info-tint px-2.5 py-1 text-xs font-medium text-info">
          GRAP Stage {reply.grap_stage}
        </span>
      )}
      {reply.grounding_note && (
        <span className="rounded-full border border-border bg-subtle px-2.5 py-1 text-xs font-medium text-text-2">
          {reply.grounding_note}
        </span>
      )}
    </div>
  );
}

function ReplyRecommendations({ items }: { items: ChatRecommendation[] }) {
  if (items.length === 0) return null;
  return (
    <ul className="space-y-2 border-t border-border pt-3">
      {items.map((rec) => (
        <li
          key={rec.action_id}
          className="flex items-start justify-between gap-3 rounded-[6px] border border-border bg-subtle px-3 py-2.5 text-sm"
        >
          <div className="flex items-start gap-2">
            <ShieldCheck size={16} className="mt-0.5 shrink-0 text-accent" aria-hidden />
            <div>
              <div className="font-medium text-text">{rec.title}</div>
              <div className="text-xs text-text-2">{rec.why}</div>
            </div>
          </div>
          <span className="shrink-0 rounded-full border border-border bg-surface px-2 py-0.5 text-xs text-text-2">
            {rec.tag === "ai_wording" ? "AI wording" : "Rule"}
          </span>
        </li>
      ))}
    </ul>
  );
}

function LiveReplyCard({ reply }: { reply: ChatResponse }) {
  return (
    <article aria-live="polite" className="purvai-card space-y-4 bg-surface p-5">
      {reply.note && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-[6px] border border-border bg-info-tint px-3 py-2 text-sm text-info"
        >
          <Info size={16} className="shrink-0" aria-hidden />
          <span>{reply.note}</span>
        </div>
      )}
      {reply.out_of_scope && (
        <p className="text-sm font-medium text-text-2">
          I can help with air quality and keeping your household safer.
        </p>
      )}
      <p className="whitespace-pre-wrap text-text">{reply.answer}</p>
      <ReplyDataChips reply={reply} />
      <ReplyRecommendations items={reply.recommendations} />
      {reply.needs_doctor_note && (
        <div
          role="status"
          className="flex items-start gap-2 rounded-[6px] border border-border bg-info-tint px-3 py-2.5 text-sm text-info"
        >
          <Info size={16} className="mt-0.5 shrink-0" aria-hidden />
          <span>
            Consult a doctor if breathing discomfort, wheezing, or chest symptoms persist.
          </span>
        </div>
      )}
      <p className="text-xs text-muted">{sourceFooterText(reply.generated_by)}</p>
    </article>
  );
}

export function ChatMessageThread({ turns, isPending }: { turns: ChatTurn[]; isPending: boolean }) {
  return (
    <div role="log" aria-label="Conversation" className="space-y-4">
      {turns.map((turn) => {
        if (turn.role === "user") {
          return (
            <div
              key={turn.id}
              className="ml-auto max-w-[85%] rounded-[10px] border border-border bg-subtle px-4 py-3 text-sm text-text"
            >
              <div className="mb-1 text-xs font-medium text-muted">You</div>
              <p className="whitespace-pre-wrap">{turn.userText}</p>
            </div>
          );
        }
        if (turn.historyText !== undefined) {
          return (
            <article key={turn.id} className="purvai-card space-y-2 bg-surface p-5">
              <p className="whitespace-pre-wrap text-text">{turn.historyText}</p>
              <p className="text-xs text-muted">
                {sourceFooterText(turn.historyGeneratedBy ?? "template")}
              </p>
            </article>
          );
        }
        return turn.reply ? <LiveReplyCard key={turn.id} reply={turn.reply} /> : null;
      })}

      {isPending && (
        <div aria-busy="true" className="purvai-card space-y-2 bg-surface p-5">
          <div className="text-sm text-text-2">Checking the air data…</div>
          <div className="h-4 w-3/4 animate-pulse rounded bg-subtle" />
          <div className="h-4 w-1/2 animate-pulse rounded bg-subtle" />
        </div>
      )}
    </div>
  );
}
