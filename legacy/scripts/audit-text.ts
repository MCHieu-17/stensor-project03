import { listProjects } from "../src/core/store";

const BAD = /\.{3,}|\u2026/u;

async function main() {
  const projects = await listProjects();
  let total = 0;
  for (const project of projects) {
    let projectCount = 0;
    for (const attempt of project.attempts) {
      for (const variant of attempt.variants) {
        variant.outline.forEach((chapter, index) => {
          if (!BAD.test(chapter.narration)) return;
          projectCount += 1;
          console.log(
            `[plan] ${project.id} · ${attempt.id} · ${variant.platform} · ch${index + 1}: ${chapter.narration.slice(0, 100)}`,
          );
        });
      }
    }
    for (const post of project.posts) {
      post.variant.outline.forEach((chapter, index) => {
        if (!BAD.test(chapter.narration)) return;
        projectCount += 1;
        console.log(
          `[${post.status}] ${project.id} · ${post.id} · ch${index + 1}: ${chapter.narration.slice(0, 100)}`,
        );
      });
    }
    total += projectCount;
  }
  console.log(`\nTìm thấy ${total} chương có dấu ba chấm trong ${projects.length} dự án.`);
  if (total) {
    console.log("Các video mới đã bị chặn trước TTS. Dự án cũ cần lên kế hoạch lại nếu muốn sửa.");
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
