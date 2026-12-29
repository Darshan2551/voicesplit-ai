import "./style.css";
export const metadata = {
  title: "VoiceSplit AI · Audio studio",
  description:
    "Prepare separate versions of one recording for different audiences.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
