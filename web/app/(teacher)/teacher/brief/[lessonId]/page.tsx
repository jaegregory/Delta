"use client";

import { useParams } from "next/navigation";
import { LessonBriefView } from "@/components/teaching/teacher/LessonBrief";

export default function BriefPage() {
  const params = useParams<{ lessonId: string }>();
  return <LessonBriefView lessonId={params.lessonId} />;
}
