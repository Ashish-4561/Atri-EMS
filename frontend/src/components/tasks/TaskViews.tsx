import { useMemo, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import type { TaskOut, TaskStatus } from "../../types/tasks";
import { PriorityBadge, TASK_STATUS_OPTIONS, TaskStatusBadge } from "./TaskBadges";

export function TaskKanbanBoard({
  tasks,
  onSelectTask,
}: {
  tasks: TaskOut[];
  onSelectTask: (task: TaskOut) => void;
}) {
  const columns = useMemo(() => {
    const grouped: Record<TaskStatus, TaskOut[]> = {
      pending: [],
      in_progress: [],
      submitted_for_verification: [],
      approved: [],
      rejected: [],
      overdue: [],
      cancelled: [],
    };
    for (const t of tasks) {
      grouped[t.status].push(t);
    }
    return grouped;
  }, [tasks]);

  return (
    <div className="flex gap-4 overflow-x-auto pb-3">
      {TASK_STATUS_OPTIONS.map((col) => {
        const colTasks = columns[col.value];
        return (
          <div
            key={col.value}
            className="flex w-72 shrink-0 flex-col rounded-xl border border-[#E8ECE9] bg-[#F7F8F6]"
          >
            <div className="flex items-center justify-between border-b border-[#E8ECE9] bg-white px-4 py-3 rounded-t-xl">
              <span className="text-xs font-semibold text-[#252B28]">{col.label}</span>
              <span className="rounded-full bg-[#F7F8F6] px-2 py-0.5 text-xs font-medium text-[#858D88]">
                {colTasks.length}
              </span>
            </div>
            <div className="flex-1 space-y-2.5 p-3">
              {colTasks.length === 0 ? (
                <p className="py-6 text-center text-xs text-[#858D88]">No tasks</p>
              ) : (
                colTasks.map((task) => (
                  <button
                    key={task.id}
                    type="button"
                    onClick={() => onSelectTask(task)}
                    className="w-full rounded-lg border border-[#E8ECE9] bg-white p-3 text-left shadow-xs transition-colors hover:border-[#477A65]/50"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <code className="text-[11px] font-medium text-[#477A65]">
                        {task.task_code}
                      </code>
                      <PriorityBadge priority={task.priority} />
                    </div>
                    <p className="mt-1.5 text-sm font-medium text-[#252B28] line-clamp-2">
                      {task.title}
                    </p>
                    <div className="mt-2 space-y-0.5 text-[11px] text-[#858D88]">
                      <p>{task.branch.name}</p>
                      <p>
                        {task.assigned_employee ? task.assigned_employee.full_name : "Unassigned"}
                      </p>
                      <p className="text-[#252B28]">Due: {task.due_date}</p>
                    </div>
                  </button>
                ))
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function TaskCalendarView({
  tasks,
  onSelectTask,
}: {
  tasks: TaskOut[];
  onSelectTask: (task: TaskOut) => void;
}) {
  const [cursor, setCursor] = useState(() => {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });

  const year = cursor.getFullYear();
  const month = cursor.getMonth();

  const tasksByDate = useMemo(() => {
    const map = new Map<string, TaskOut[]>();
    for (const task of tasks) {
      const list = map.get(task.due_date) ?? [];
      list.push(task);
      map.set(task.due_date, list);
    }
    return map;
  }, [tasks]);

  const firstDayOffset = (new Date(year, month, 1).getDay() + 6) % 7; // Mon=0..Sun=6
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const cells: (number | null)[] = [
    ...Array.from({ length: firstDayOffset }, () => null),
    ...Array.from({ length: daysInMonth }, (_, i) => i + 1),
  ];
  while (cells.length % 7 !== 0) {
    cells.push(null);
  }

  const monthLabel = cursor.toLocaleDateString(undefined, { month: "long", year: "numeric" });

  return (
    <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
      <div className="flex items-center justify-between border-b border-[#E8ECE9] px-5 py-3.5">
        <h3 className="text-sm font-semibold text-[#252B28]">{monthLabel}</h3>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setCursor(new Date(year, month - 1, 1))}
            aria-label="Previous month"
            className="rounded-lg border border-[#E8ECE9] p-1.5 text-[#252B28] hover:bg-[#F7F8F6]"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => {
              const now = new Date();
              setCursor(new Date(now.getFullYear(), now.getMonth(), 1));
            }}
            className="rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
          >
            Today
          </button>
          <button
            type="button"
            onClick={() => setCursor(new Date(year, month + 1, 1))}
            aria-label="Next month"
            className="rounded-lg border border-[#E8ECE9] p-1.5 text-[#252B28] hover:bg-[#F7F8F6]"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-7 border-b border-[#E8ECE9] bg-[#F7F8F6] text-center text-xs font-medium text-[#858D88]">
        {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((day) => (
          <div key={day} className="py-2">
            {day}
          </div>
        ))}
      </div>

      <div className="grid grid-cols-7 divide-x divide-y divide-[#E8ECE9]">
        {cells.map((dayNum, idx) => {
          if (dayNum === null) {
            return <div key={`empty-${idx}`} className="min-h-24 bg-[#F7F8F6]/40 p-2" />;
          }
          const isoDate = `${year}-${String(month + 1).padStart(2, "0")}-${String(dayNum).padStart(2, "0")}`;
          const dayTasks = tasksByDate.get(isoDate) ?? [];
          return (
            <div key={isoDate} className="min-h-24 p-2 align-top">
              <div className="mb-1 text-xs font-medium text-[#858D88]">{dayNum}</div>
              <div className="space-y-1">
                {dayTasks.slice(0, 3).map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => onSelectTask(t)}
                    className="block w-full truncate rounded border border-[#E8ECE9] bg-[#F7F8F6] px-1.5 py-0.5 text-left text-[11px] font-medium text-[#252B28] hover:border-[#477A65]"
                    title={`${t.title} (${t.status})`}
                  >
                    {t.title}
                  </button>
                ))}
                {dayTasks.length > 3 && (
                  <div className="text-[10px] font-medium text-[#477A65]">
                    +{dayTasks.length - 3} more
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {tasks.length > 0 && (
        <div className="border-t border-[#E8ECE9] bg-[#F7F8F6]/50 px-5 py-2.5 text-xs text-[#858D88] flex flex-wrap items-center gap-3">
          <span>Showing {tasks.length} loaded task(s) by due date.</span>
          <TaskStatusBadge status={tasks[0].status} />
        </div>
      )}
    </div>
  );
}
