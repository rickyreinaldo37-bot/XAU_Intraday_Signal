import CalendarPanel from "@/components/CalendarPanel";
import ChartCard from "@/components/ChartCard";
import FedWatchPanel from "@/components/FedWatchPanel";
import NewsPanel from "@/components/NewsPanel";
import SignalPanel from "@/components/SignalPanel";

export default function DashboardPage() {
  return (
    <>
      <div className="dashboard-grid">
        <ChartCard />
        <SignalPanel />
      </div>
      <div className="bottom-grid">
        <CalendarPanel />
        <FedWatchPanel />
        <NewsPanel />
      </div>
    </>
  );
}
