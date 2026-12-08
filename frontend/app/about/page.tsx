import Tr from "../Translation";
import { Shell } from "../PortalUI";
export default function Page() {
  return (
    <Shell title="About JanSetu">
      <article className="card">
        <h2>
          <Tr>Connecting citizens and service teams</Tr>
        </h2>
        <p>
          <Tr>
            Citizens can report local issues and follow their progress.
            Department staff can coordinate repairs and publish updates on each
            complaint.
          </Tr>
        </p>
      </article>
    </Shell>
  );
}
