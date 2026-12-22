import { useState, type DragEvent } from "react";
import { Link } from "react-router-dom";
import { useUploads } from "../hooks/useUploads";
import { formatBytes } from "../lib/format";
import { ACCEPTED } from "../lib/upload";

export function Upload() {
  const { items, add, retry } = useUploads();
  const [over, setOver] = useState(false);

  function drop(event: DragEvent) {
    event.preventDefault();
    setOver(false);
    add(Array.from(event.dataTransfer.files));
  }

  return (
    <section>
      <h2>Upload</h2>
      <label
        className={over ? "dropzone over" : "dropzone"}
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={drop}
      >
        <strong>Drop files here or click to choose</strong>
        <span className="muted">PDF, PNG or JPG, up to 50 MB and 500 pages each</span>
        <input
          type="file"
          multiple
          accept={ACCEPTED.join(",")}
          onChange={(e) => {
            add(Array.from(e.target.files ?? []));
            e.target.value = "";
          }}
        />
      </label>
      <ul className="uploads">
        {items.map((item) => (
          <li key={item.key} className="card">
            <div className="row">
              <span>{item.file.name}</span>
              <span className="muted">{formatBytes(item.file.size)}</span>
            </div>
            <progress value={item.progress} max={1} aria-label={`Upload ${item.file.name}`} />
            <div className="row">
              <span className={item.state === "error" ? "error" : "muted"}>
                {item.state === "error" ? item.error : item.state}
              </span>
              {item.state === "error" && <button onClick={() => retry(item)}>Retry</button>}
            </div>
          </li>
        ))}
      </ul>
      {items.some((i) => i.state === "done") && (
        <p><Link to="/">Watch processing status →</Link></p>
      )}
    </section>
  );
}
