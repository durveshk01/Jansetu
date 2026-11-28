import ReportForm from "../../ReportForm";
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ category?: string }>;
}) {
  return <ReportForm category={(await searchParams).category} />;
}
