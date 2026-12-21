import { render, screen } from "@testing-library/react";
import { ListChecks } from "lucide-react";
import React from "react";
import { describe, expect, it, vi } from "vitest";
import { EmptyState, ErrorPanel } from "@/components/shared/states";
import { PriorityBadge, StatusBadge } from "@/components/ui/badge";
import { ProgressBar } from "@/components/ui/primitives";

describe("UI primitives and state components", () => {
  it("renders status and priority badges clearly", () => {
    render(
      <div>
        <StatusBadge status="in_progress" />
        <StatusBadge status="completed" />
        <PriorityBadge priority="urgent" />
      </div>
    );
    expect(screen.getByText("In progress")).toBeInTheDocument();
    expect(screen.getByText("Completed")).toBeInTheDocument();
    expect(screen.getByText("Urgent")).toBeInTheDocument();
  });

  it("clamps progressbar aria value safely", () => {
    const { rerender } = render(<ProgressBar value={140} />);
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "100");
    rerender(<ProgressBar value={-10} />);
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "0");
  });

  it("renders EmptyState and ErrorPanel retry interaction", async () => {
    const onRetry = vi.fn();
    render(
      <div>
        <EmptyState
          icon={ListChecks}
          title="No trackers yet"
          description="Create your first tracker."
        />
        <ErrorPanel message="Network unreachable" onRetry={onRetry} />
      </div>
    );
    expect(screen.getByText("No trackers yet")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Network unreachable");
    screen.getByRole("button", { name: "Try again" }).click();
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});
