import { api } from "../api";
import { useLoad } from "../hooks";
import { Badge, ErrorNote } from "./Status";

export default function Overview() {
  const health = useLoad(api.health);
  const harbor = useLoad(api.harbor);
  const stages = useLoad(api.stages);

  return (
    <>
      <h1>Overview</h1>
      <p className="lead">
        KAIRO analyzes approved open-source repositories and prepares validated coding tasks.
        This page reports what the running backend says about itself.
      </p>

      <section className="panel">
        <h2>Backend</h2>
        {health.error && <ErrorNote message={`Backend unreachable: ${health.error}`} />}
        {health.data && (
          <dl className="facts">
            <dt>Status</dt><dd>{health.data.status}</dd>
            <dt>Version</dt><dd>{health.data.version}</dd>
            <dt>Environment</dt><dd>{health.data.env}</dd>
          </dl>
        )}
      </section>

      <section className="panel">
        <h2>Harbor</h2>
        {harbor.error && <ErrorNote message={harbor.error} />}
        {harbor.data && (
          <>
            <dl className="facts">
              <dt>Required version</dt><dd>{harbor.data.required_version_prefix}x</dd>
              <dt>CLI detected</dt><dd>{harbor.data.cli_available ? "yes" : "no"}</dd>
              <dt>Specification</dt><dd>{harbor.data.spec_status}</dd>
            </dl>
            {harbor.data.spec_status !== "verified" && (
              <p className="note">
                The Harbor task layout used by KAIRO has not been verified against the
                official v0.25.x documentation. See docs/HARBOR_INTEGRATION.md.
              </p>
            )}
          </>
        )}
      </section>

      <section className="panel">
        <h2>Build status</h2>
        {stages.data && (
          <ul className="plain">
            {["implemented", "scaffolded", "not_implemented"].map((k) => (
              <li key={k}>
                <Badge kind={k as "implemented"} />{" "}
                {stages.data!.filter((s) => s.implementation === k).length} of {stages.data!.length} stages
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
