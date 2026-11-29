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
            JanSetu is an educational project for reporting civic issues,
            routing requests and following service updates. Demo records are
            fictional.
          </Tr>
        </p>
      </article>
    </Shell>
  );
}
