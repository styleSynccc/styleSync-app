import 'package:flutter/material.dart';

import '../services/ai_service.dart';

Future<bool> confirmAndDeleteTwin(
  BuildContext context, {
  required int twinCount,
  required Future<void> Function() delete,
}) async {
  final messenger = ScaffoldMessenger.of(context);
  if (twinCount <= 1) {
    messenger
      ..hideCurrentSnackBar()
      ..showSnackBar(const SnackBar(content: Text('You only have one twin.')));
    return false;
  }

  final confirmed = await showDialog<bool>(
    context: context,
    builder: (dialogContext) => AlertDialog(
      title: const Text('Delete this virtual twin?'),
      content: const Text('This permanently removes the selected twin.'),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(dialogContext, false),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: () => Navigator.pop(dialogContext, true),
          child: const Text('Delete'),
        ),
      ],
    ),
  );
  if (confirmed != true || !context.mounted) return false;

  try {
    await delete();
    return true;
  } catch (error) {
    if (context.mounted) {
      messenger.showSnackBar(
        SnackBar(
          content: Text(
            error is AiServiceException
                ? error.message
                : 'Could not delete this twin. Please try again.',
          ),
        ),
      );
    }
    return false;
  }
}
