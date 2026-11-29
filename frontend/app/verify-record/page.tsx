import Tr from "../Translation";
import Link from "next/link";
import { Shell } from "../PortalUI";
export default function Page() {
  return (
    <Shell title="Verify an audit record">
      <div className="card">
        <p>
          <Tr>
            Open a complaint to check its local audit chain and inspect the
            first broken link.
          </Tr>
        </p>
        <Link className="btn" href="/citizen/complaints">
          <Tr>View complaints</Tr>
        </Link>
      </div>
    </Shell>
  );
}
