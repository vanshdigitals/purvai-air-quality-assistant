import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type KeyboardEvent, type RefObject } from "react";

import {
  ApiError,
  deleteConversations,
  fetchConversations,
  fetchHousehold,
  postChat,
  type ConversationMessage,
} from "../../lib/api";
import type { ChatTurn } from "./AskSections";

function formatChatError(err: unknown): string {
  if (err instanceof ApiError && err.status === 429) {
    return `Too many questions. Try again in ${err.retryAfterSeconds ?? 60} seconds.`;
  }
  if (err instanceof ApiError) return err.message;
  return "Could not answer your question right now.";
}

function mapSavedMessages(messages: ConversationMessage[] | undefined): ChatTurn[] {
  if (!messages) return [];
  return messages.map((msg) => ({
    id: `saved-${msg.id}`,
    role: msg.role,
    userText: msg.role === "user" ? msg.text : undefined,
    historyText: msg.role === "assistant" ? msg.text : undefined,
    historyGeneratedBy: msg.generated_by,
  }));
}

function resolveDisplayedTurns(
  saveChatEnabled: boolean,
  savedMessages: ConversationMessage[] | undefined,
  sessionTurns: ChatTurn[]
): ChatTurn[] {
  if (!saveChatEnabled) return sessionTurns;
  const saved = mapSavedMessages(savedMessages);
  // Show optimistic sessionTurns before saved history catches up.
  return saved.length > 0 ? saved : sessionTurns;
}

function canSendMessage(draft: string, isPending: boolean, isOnline: boolean): boolean {
  const trimmedLen = draft.trim().length;
  return trimmedLen > 0 && draft.length <= 500 && !isPending && isOnline;
}

function useChatMutations(
  saveChatEnabled: boolean,
  composerRef: RefObject<HTMLTextAreaElement | null>,
  setSessionTurns: React.Dispatch<React.SetStateAction<ChatTurn[]>>,
  setLastFailedMessage: (msg: string | null) => void,
  setConfirmDeleteOpen: (open: boolean) => void
) {
  const queryClient = useQueryClient();

  const chatMutation = useMutation({
    mutationFn: (message: string) => postChat(message),
    onSuccess: (reply, sentMessage) => {
      setLastFailedMessage(null);
      const suffix = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setSessionTurns((prev) => [
        ...prev,
        { id: `u-${suffix}`, role: "user", userText: sentMessage },
        { id: `a-${suffix}`, role: "assistant", reply },
      ]);
      if (saveChatEnabled) {
        void queryClient.invalidateQueries({ queryKey: ["conversations"] });
      }
      composerRef.current?.focus();
    },
    onError: (_err, sentMessage) => setLastFailedMessage(sentMessage),
  });

  const deleteMutation = useMutation({
    mutationFn: deleteConversations,
    onSuccess: () => {
      setSessionTurns([]);
      setConfirmDeleteOpen(false);
      queryClient.setQueryData(["conversations"], { messages: [] });
    },
  });

  return { chatMutation, deleteMutation };
}

export function useAskChat(composerRef: RefObject<HTMLTextAreaElement | null>) {
  const [draft, setDraft] = useState("");
  const [sessionTurns, setSessionTurns] = useState<ChatTurn[]>([]);
  const [lastFailedMessage, setLastFailedMessage] = useState<string | null>(null);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);

  const isOnline = typeof window !== "undefined" ? window.navigator.onLine : true;

  const householdQuery = useQuery({
    queryKey: ["household"],
    queryFn: fetchHousehold,
    retry: false,
  });
  const saveChatEnabled = Boolean(householdQuery.data?.settings.save_chat);

  const historyQuery = useQuery({
    queryKey: ["conversations"],
    queryFn: fetchConversations,
    enabled: Boolean(householdQuery.data && saveChatEnabled),
    retry: false,
  });

  const { chatMutation, deleteMutation } = useChatMutations(
    saveChatEnabled,
    composerRef,
    setSessionTurns,
    setLastFailedMessage,
    setConfirmDeleteOpen
  );

  const canSend = canSendMessage(draft, chatMutation.isPending, isOnline);

  const sendMessage = (text: string) => {
    if (!canSendMessage(text, chatMutation.isPending, isOnline)) return;
    setDraft("");
    chatMutation.mutate(text.trim());
    composerRef.current?.focus();
  };

  const handleComposerKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (canSend) sendMessage(draft);
    }
  };

  const displayedTurns = resolveDisplayedTurns(
    saveChatEnabled,
    historyQuery.data?.messages,
    sessionTurns
  );

  return {
    draft,
    setDraft,
    confirmDeleteOpen,
    setConfirmDeleteOpen,
    lastFailedMessage,
    isOnline,
    householdLoaded: Boolean(householdQuery.data),
    saveChatEnabled,
    canSend,
    displayedTurns,
    isChatPending: chatMutation.isPending,
    isChatError: chatMutation.isError,
    errorText: formatChatError(chatMutation.error),
    isDeletePending: deleteMutation.isPending,
    confirmDelete: () => deleteMutation.mutate(),
    sendMessage,
    handleComposerKeyDown,
  };
}
