"use client";

import { useParams } from "next/navigation";
import { LessonConsole } from "@/components/teaching/teacher/LessonConsole";

export default function ConsolePage() {
  const params = useParams<{ lessonId: string }>();
  return <LessonConsole lessonId={params.lessonId} />;
}
