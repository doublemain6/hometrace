import { readFile, writeFile, mkdir, access } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const root = fileURLToPath(new URL('../', import.meta.url))
const project = path.join(root, 'dist', 'build', 'app')
try {
  const source = JSON.parse(await readFile(path.join(root, 'src', 'manifest.json'), 'utf8'))
  const compiled = JSON.parse(await readFile(path.join(project, 'manifest.json'), 'utf8'))
  if (!/^__UNI__[A-F\d]+$/i.test(source.appid || '') || compiled.id !== source.appid) {
    throw new Error('请先在 HBuilderX 中获取真实 AppID，再运行 npm run build:app。')
  }
  if (compiled.plus?.['uni-app']?.control !== 'uni-v3') throw new Error('当前目录不是 Vue 3 App 资源，请重新编译。')
  await access(path.join(project, 'app-service.js'))
  const config = {
    project: project.replaceAll('\\', '/'), platform: 'android', iscustom: false, safemode: false,
    sourceMap: false, splashads: false, rpads: false, unimpads: false, ignoreWarnings: false,
    android: { packagename: 'com.doublemain.hometrace', androidpacktype: '3', channels: '' },
  }
  const directory = path.join(root, 'local-data')
  await mkdir(directory, { recursive: true })
  const destination = path.join(directory, 'android-pack.json')
  await writeFile(destination, JSON.stringify(config, null, 2) + '\n', 'utf8')
  console.log('Android 云打包配置已生成：' + destination)
  console.log('AppID：' + compiled.id)
  console.log('请先用 HBuilderX CLI 导入项目：' + project)
  console.log('再使用 cli pack --config 指向上面的 JSON 文件。')
} catch (error) {
  console.error(error.code === 'ENOENT' ? '缺少 App 编译资源，请先运行 npm run build:app。' : error.message)
  process.exitCode = 1
}
