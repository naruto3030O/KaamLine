/** The job SMS as a worker sees it: a message bubble, in the phone's own plain font. */
export function SmsBubble({ text }: { text: string }) {
  return (
    <p className="relative max-w-[22rem] rounded-2xl rounded-bl-md border border-accent/20 bg-white/60 px-4 py-3 text-[0.9375rem] leading-relaxed text-foreground"
      data-testid="sms-preview" lang="en">
      {text}
    </p>
  )
}
