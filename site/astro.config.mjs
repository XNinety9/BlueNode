// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import svelte from '@astrojs/svelte';
import starlightLinksValidator from 'starlight-links-validator';

const section = (label, prefix, slugs) => ({
	label,
	items: slugs.map((s) => `${prefix}/${s}`),
});

// https://astro.build/config
export default defineConfig({
	site: 'https://xninety9.github.io',
	base: '/BlueNode',
	integrations: [
		starlight({
			title: 'BlueNode',
			description: 'Flow-based programming in Python, with a modern editor, a built-in dashboard and an MCP server.',
			logo: { src: './src/assets/logo.svg' },
			favicon: '/favicon.svg',
			social: [{ icon: 'github', label: 'GitHub', href: 'https://github.com/XNinety9/BlueNode' }],
			editLink: { baseUrl: 'https://github.com/XNinety9/BlueNode/edit/develop/site/' },
			customCss: [
				'@fontsource-variable/inter',
				'@fontsource-variable/jetbrains-mono',
				'./src/styles/theme.css',
			],
			plugins: [starlightLinksValidator()],
			sidebar: [
				section('Getting started', 'getting-started', ['install', 'first-flow']),
				section('Guides', 'guides', [
					'dashboard', 'charts', 'subflows', 'variables', 'server-nodes',
					'apple-home', 'ai-mcp', 'from-node-red', 'security',
				]),
				section('Writing nodes', 'nodes', ['node-studio', 'by-hand', 'node-api', 'widgets', 'packs', 'testing']),
				{ label: 'Node reference', collapsed: true, items: [{ autogenerate: { directory: 'reference', collapsed: true } }] },
				section('Contributing', 'contributing', ['architecture', 'tests', 'git-flow']),
			],
		}),
		svelte(),
	],
});
