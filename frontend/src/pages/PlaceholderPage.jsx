import PageHeader from "../components/common/PageHeader";

export default function PlaceholderPage({
  title,
  description,
  icon: Icon,
}) {
  return (
    <div className="page">
      <PageHeader
        title={title}
        description={description}
      />

      <section className="panel">
        <div className="empty-state">
          {Icon && <Icon size={36} />}

          <h3>{title}</h3>

          <p>
            This module will be implemented in
            an upcoming development phase.
          </p>
        </div>
      </section>
    </div>
  );
}