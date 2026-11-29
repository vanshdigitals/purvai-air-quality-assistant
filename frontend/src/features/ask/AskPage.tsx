import { Trash2 } from "lucide-react";
import { useRef } from "react";
import { Link } from "react-router";

import { AskComposer, AskDeleteDialog, AskErrorBanner } from "./AskComposer";
import { AskEmptyState, ChatMessageThread } from "./AskSections";
import { useAskChat } from "./useAskChat";

export default function AskPage() {
  const composerRef = useRef<HTMLTextAreaElement>(null);
  const deleteBtnRef = useRef<HTMLButtonElement>(null);
  const chat = useAskChat(composerRef);
  const hasHistoryToDelete = chat.saveChatEnabled && chat.displayedTurns.length > 0;

  return (
    <div className="mx-auto max-w-[720px] space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <h1>Ask Purvai</h1>
          <p className="text-text-2">
            Evidence-grounded answers using your household rules and local air readings.
          </p>
        </div>

        {hasHistoryToDelete && (
          <button
            ref={deleteBtnRef}
            type="button"
            onClick={() => chat.setConfirmDeleteOpen(true)}
            className="purvai-btn purvai-btn-danger-subtle"
          >
            <Trash2 size={16} aria-hidden />
            <span>Delete chat history</span>
          </button>
        )}
      </div>

      {chat.householdLoaded && !chat.saveChatEnabled && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 rounded-[6px] border border-border bg-subtle px-4 py-2.5 text-sm text-text-2"
        >
          <span>Chat history is off. Nothing is saved.</span>
          <Link to="/settings" className="font-medium text-primary underline underline-offset-4">
            Settings
          </Link>
        </div>
      )}

      {chat.displayedTurns.length === 0 && !chat.isChatPending && (
        <AskEmptyState
          disabled={!chat.isOnline || chat.isChatPending}
          onSelectQuestion={chat.sendMessage}
        />
      )}

      <ChatMessageThread turns={chat.displayedTurns} isPending={chat.isChatPending} />

      {chat.isChatError && (
        <AskErrorBanner
          errorText={chat.errorText}
          lastFailedMessage={chat.lastFailedMessage}
          onRetry={chat.sendMessage}
        />
      )}

      <AskComposer
        draft={chat.draft}
        canSend={chat.canSend}
        composerRef={composerRef}
        onDraftChange={chat.setDraft}
        onKeyDown={chat.handleComposerKeyDown}
        onSubmit={() => chat.sendMessage(chat.draft)}
      />

      <AskDeleteDialog
        open={chat.confirmDeleteOpen}
        isPending={chat.isDeletePending}
        returnFocusRef={deleteBtnRef}
        onClose={() => chat.setConfirmDeleteOpen(false)}
        onConfirm={chat.confirmDelete}
      />
    </div>
  );
}
