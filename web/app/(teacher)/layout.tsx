import { CapabilityAccessProvider } from "@/components/access/CapabilityAccessContext";
import CapabilityGate from "@/components/access/CapabilityGate";
import { TeacherSidebar } from "@/components/teaching/teacher/TeacherSidebar";

export default function TeacherLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <CapabilityAccessProvider>
      <div className="flex h-screen overflow-hidden">
        <TeacherSidebar />
        <main className="flex-1 overflow-hidden bg-[var(--background)]">
          <CapabilityGate>{children}</CapabilityGate>
        </main>
      </div>
    </CapabilityAccessProvider>
  );
}
