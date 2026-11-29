import { agent, isAuthed } from "../../auth";

export const dynamic = "force-dynamic";

export async function GET() {
  if (!(await isAuthed())) return new Response("Niet ingelogd", { status: 401 });
  const csv = await agent<string>("/admin/leads.csv");
  return new Response(csv, {
    headers: {
      "Content-Type": "text/csv; charset=utf-8",
      "Content-Disposition": `attachment; filename="slimmekoppen-aanvragen-${new Date().toISOString().slice(0, 10)}.csv"`,
    },
  });
}
