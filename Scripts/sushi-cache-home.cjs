#!/usr/bin/env node
/*
 * This source file is part of the Grove FHIR open-source project
 *
 * SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
 *
 * SPDX-License-Identifier: MIT
 */

'use strict';

const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const cacheHome = process.env.GROVE_FHIR_TOOL_HOME;
if (!cacheHome || !path.isAbsolute(cacheHome)) {
  throw new Error('GROVE_FHIR_TOOL_HOME must be an absolute path');
}

// SUSHI's package loader calls os.homedir() directly and exposes no cache-path
// option. Scope that lookup to Grove's exact offline tool home without changing
// the process HOME environment inherited by Bundler, Jekyll, or the host user.
os.homedir = () => cacheHome;


// SUSHI loads its implicit R4 tooling package at low priority, before authored
// dependencies. Keep that order and use the same exact archive as Publisher.
const sushiPackage = require.resolve('fsh-sushi/package.json');
const sushi = require(sushiPackage);
const sushiEntry = path.resolve(path.dirname(sushiPackage), sushi.bin.sushi);
if (process.argv[1] && fs.existsSync(process.argv[1]) &&
    fs.realpathSync(process.argv[1]) === fs.realpathSync(sushiEntry)) {
  const { AUTOMATIC_DEPENDENCIES } = require('fsh-sushi/dist/utils/Processing.js');
  const matches = AUTOMATIC_DEPENDENCIES.filter(entry => entry.packageId === 'hl7.fhir.uv.tools.r4');
  if (sushi.version !== '3.21.1' || matches.length !== 1 ||
      matches[0].version !== 'latest' || matches[0].priority !== 'Low' ||
      matches[0].fhirVersions.join(',') !== 'R4,R4B') {
    throw new Error('Review the implicit SUSHI R4 tooling pin for this SUSHI version');
  }
  const version = '1.3.0';
  const metadataPath = path.join(cacheHome, '.fhir', 'packages',
    `hl7.fhir.uv.tools.r4#${version}`, 'package', 'package.json');
  const metadata = JSON.parse(fs.readFileSync(metadataPath, 'utf8'));
  if (metadata.name !== matches[0].packageId || metadata.version !== version) {
    throw new Error('Missing or mismatched pinned SUSHI R4 tooling package');
  }
  matches[0].version = version;
}
