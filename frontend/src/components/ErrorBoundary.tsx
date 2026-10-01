import { Component, type ErrorInfo, type ReactNode } from "react";

/** Keeps one broken page from blanking the whole dashboard.
 *
 * Without this, a render-time TypeError takes the entire app down to a white screen with
 * nothing on it: the reader cannot tell a crash from an empty database, and the only clue
 * is in the browser console. A page that cannot render should say so and leave the
 * navigation usable.
 */
export class ErrorBoundary extends Component<
  { children: ReactNode },
  { error: Error | null }
> {
  state: { error: Error | null } = { error: null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("page failed to render", error, info.componentStack);
  }

  render() {
    const { error } = this.state;
    if (!error) return this.props.children;
    return (
      <div role="alert"
           className="bg-[var(--color-panel)] border border-[var(--color-warn)] rounded-lg p-5">
        <h2 className="text-lg font-semibold text-[var(--color-warn)]">
          This page could not be displayed
        </h2>
        <p className="text-sm text-[var(--color-muted)] mt-2 max-w-[78ch]">
          The data it received was not the shape it expected. This usually means the API is
          serving a report that has not been generated yet, or the evidence database is
          empty. The rest of the dashboard still works.
        </p>
        <pre className="text-[12px] text-[var(--color-muted)] mt-3 whitespace-pre-wrap">
          {error.message}
        </pre>
      </div>
    );
  }
}
