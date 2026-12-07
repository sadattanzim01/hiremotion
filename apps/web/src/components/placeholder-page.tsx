export function PlaceholderPage({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-2 p-8 text-center">
      <h2 className="text-2xl font-semibold">{title}</h2>
      <p className="max-w-md text-muted-foreground">{description}</p>
    </div>
  );
}
