/*
 * This source file is part of the Grove FHIR open-source project
 * SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
 * SPDX-License-Identifier: MIT
 */

import org.hl7.fhir.utilities.npm.NpmPackage;
import org.hl7.fhir.utilities.npm.NpmPackageIndexBuilder;
import org.hl7.fhir.validation.SQLiteINpmPackageIndexBuilderDBImpl.SQLiteINpmPackageIndexBuilderDBImplFactory;

/** Run the Publisher's standard on-disk package loading/indexing routine. */
class NormalizePackageIndexes {
    public static void main(String[] packages) throws Exception {
        NpmPackageIndexBuilder.setExtensionFactory(new SQLiteINpmPackageIndexBuilderDBImplFactory());
        for (String directory : packages) {
            NpmPackage.fromFolder(directory);
        }
    }
}
