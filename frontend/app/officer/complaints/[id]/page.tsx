import ComplaintDetail from "../../../ComplaintDetail";
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  return <ComplaintDetail id={(await params).id} staff />;
}
